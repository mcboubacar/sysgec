import logging
import subprocess
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import UUID

from botocore.exceptions import ClientError, HTTPClientError
from botocore.exceptions import ConnectionError as StorageConnectionError
from celery import Celery
from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import (
    URL,
    ColumnElement,
    Engine,
    Select,
    and_,
    create_engine,
    func,
    make_url,
    or_,
    select,
    tuple_,
    update,
)
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.document_services import OCR_MIME_TYPES, extract_text, get_storage, normalize_text
from app.models import (
    Assignment,
    AssignmentKind,
    AssignmentPurpose,
    AssignmentStatus,
    ConfidentialityLevel,
    Correspondence,
    CorrespondenceType,
    Document,
    DocumentSecurityStatus,
    IncomingStatus,
    Notification,
    OcrStatus,
    OrganizationalUnit,
    Role,
    RoleCode,
    User,
    UserRoleScope,
)
from app.reply_workflow import reply_submitted

logger = logging.getLogger(__name__)
OCR_MAX_ATTEMPTS = 3
OCR_PROCESSING_LEASE = timedelta(minutes=10)
OCR_PUBLICATION_LEASE = timedelta(minutes=2)
OCR_BATCH_SIZE = 100
OCR_FAILURE = "Échec du traitement OCR"

settings = get_settings()
celery_app = Celery("sysgec", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.broker_transport_options = {
    "socket_connect_timeout": 3,
    "socket_timeout": 5,
    "max_retries": 1,
}
celery_app.conf.task_publish_retry_policy = {
    "max_retries": 1,
    "interval_start": 0.2,
    "interval_step": 0.2,
    "interval_max": 1,
}
celery_app.conf.beat_schedule = {
    "reconcile-ocr-every-minute": {
        "task": "app.worker.reconcile_document_ocr",
        "schedule": 60.0,
        "options": {"expires": 60},
    },
    "deadline-notifications-every-15-minutes": {
        "task": "app.worker.create_deadline_notifications",
        "schedule": 900.0,
    },
}


def _sync_database_url(url: str) -> URL:
    parsed = make_url(url)
    if parsed.get_backend_name() == "postgresql":
        return parsed.set(drivername="postgresql+psycopg")
    if parsed.get_backend_name() == "sqlite":
        return parsed.set(drivername="sqlite")
    return parsed


@lru_cache(maxsize=1)
def _worker_engine(url: str) -> Engine:
    # Initialisation paresseuse dans le processus Celery qui exécute la tâche.
    return create_engine(_sync_database_url(url), pool_pre_ping=True, hide_parameters=True)


def _eligible_ocr(now: datetime, reservation: datetime | None = None) -> ColumnElement[bool]:
    if reservation is None:
        available = and_(
            Document.ocr_status.in_((OcrStatus.QUEUED, OcrStatus.PROCESSING)),
            or_(Document.ocr_lease_until.is_(None), Document.ocr_lease_until <= now),
        )
    else:
        # Seul le message de cette réservation peut la consommer avant son terme.
        available = and_(
            Document.ocr_status == OcrStatus.QUEUED,
            Document.ocr_lease_until == reservation,
        )
    return and_(
        Document.security_status == DocumentSecurityStatus.CLEAN,
        Document.mime_type.in_(OCR_MIME_TYPES),
        available,
    )


def _claim_ocr(identifier: UUID, reservation: datetime | None) -> Document | None:
    now = datetime.now(UTC)
    claim = (
        update(Document)
        .where(
            Document.id == identifier,
            _eligible_ocr(now, reservation),
            Document.ocr_attempts < OCR_MAX_ATTEMPTS,
        )
        .values(
            ocr_status=OcrStatus.PROCESSING,
            ocr_attempts=Document.ocr_attempts + 1,
            ocr_lease_until=now + OCR_PROCESSING_LEASE,
            failure_reason=None,
        )
        .returning(Document)
    )
    with Session(_worker_engine(settings.database_url), expire_on_commit=False) as session:
        with session.begin():
            return session.scalar(claim)


def _temporary_failure(exc: Exception) -> bool:
    if isinstance(exc, ClientError):
        return exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") in {
            408,
            429,
            500,
            502,
            503,
            504,
        }
    return isinstance(
        exc,
        (
            OSError,
            RuntimeError,
            subprocess.TimeoutExpired,
            SoftTimeLimitExceeded,
            StorageConnectionError,
            HTTPClientError,
        ),
    )


def _process_claim(document: Document) -> str:
    retry_at = None
    try:
        content = get_storage().get(document.storage_key)
        text = extract_text(
            document.original_filename,
            document.mime_type,
            content,
            settings.ocr_languages,
        )
        normalized = normalize_text(text)
        outcome = OcrStatus.COMPLETED
    except Exception as exc:
        if document.ocr_attempts < OCR_MAX_ATTEMPTS and _temporary_failure(exc):
            outcome = OcrStatus.QUEUED
            retry_at = datetime.now(UTC) + timedelta(minutes=2 ** (document.ocr_attempts - 1))
        else:
            outcome = OcrStatus.FAILED

    # Ni le stockage ni les processus OCR ne s'exécutent sous verrou SQL.
    finish = (
        update(Document)
        .where(
            Document.id == document.id,
            Document.security_status == DocumentSecurityStatus.CLEAN,
            Document.ocr_status == OcrStatus.PROCESSING,
            Document.ocr_attempts == document.ocr_attempts,
            Document.ocr_lease_until == document.ocr_lease_until,
            Document.ocr_lease_until > datetime.now(UTC),
        )
        .values(
            ocr_status=outcome,
            ocr_lease_until=retry_at,
            failure_reason=OCR_FAILURE if outcome == OcrStatus.FAILED else None,
        )
        .returning(Document.id)
    )
    if outcome == OcrStatus.COMPLETED:
        finish = finish.values(extracted_text=text, normalized_text=normalized)
    with Session(_worker_engine(settings.database_url)) as session, session.begin():
        return outcome.value if session.scalar(finish) is not None else "skipped"


@celery_app.task(acks_late=True, ignore_result=True, soft_time_limit=540, time_limit=570)
def process_document_ocr(document_id: str, reservation: str | None = None) -> str:
    try:
        identifier = UUID(document_id)
        marker = datetime.fromisoformat(reservation) if reservation is not None else None
    except (ValueError, TypeError, AttributeError):
        return "skipped"
    try:
        document = _claim_ocr(identifier, marker)
        if document is None:
            return "skipped"
        return _process_claim(document)
    except SQLAlchemyError:
        # Évite de remonter le texte OCR ou les paramètres SQL au journal Celery.
        raise RuntimeError("Base de données OCR indisponible") from None


def _reserve_ocr_batch(now: datetime, marker: datetime) -> list[UUID]:
    pending = (
        select(Document.id, Document.ocr_attempts)
        .where(_eligible_ocr(now))
        .order_by(func.coalesce(Document.ocr_lease_until, Document.created_at), Document.id)
        .limit(OCR_BATCH_SIZE)
        .with_for_update(skip_locked=True)
    )
    with Session(_worker_engine(settings.database_url)) as session, session.begin():
        rows = session.execute(pending).all()
        exhausted = [row.id for row in rows if row.ocr_attempts >= OCR_MAX_ATTEMPTS]
        ready = [row.id for row in rows if row.ocr_attempts < OCR_MAX_ATTEMPTS]
        if exhausted:
            # Un arrêt brutal lors de la dernière tentative ne doit pas relancer le document.
            session.execute(
                update(Document)
                .where(Document.id.in_(exhausted), _eligible_ocr(now))
                .values(
                    ocr_status=OcrStatus.FAILED, ocr_lease_until=None, failure_reason=OCR_FAILURE
                )
            )
        if not ready:
            return []
        return list(
            session.scalars(
                update(Document)
                .where(Document.id.in_(ready), _eligible_ocr(now))
                .values(ocr_status=OcrStatus.QUEUED, ocr_lease_until=marker)
                .returning(Document.id)
            )
        )


@celery_app.task(acks_late=True, ignore_result=True)
def reconcile_document_ocr() -> int:
    now = datetime.now(UTC)
    marker = now + OCR_PUBLICATION_LEASE
    try:
        identifiers = _reserve_ocr_batch(now, marker)
    except SQLAlchemyError:
        raise RuntimeError("Réconciliation OCR indisponible") from None
    published = 0
    for identifier in identifiers:
        try:
            process_document_ocr.apply_async(
                args=[str(identifier), marker.isoformat()],
                expires=marker,
                retry=False,
                ignore_result=True,
            )
        except Exception:
            # Les réservations non publiées redeviendront éligibles à expiration.
            logger.warning("Publication OCR interrompue, reprise automatique prévue")
            break
        published += 1
    return published


DEADLINE_BATCH_SIZE = 100


def _utc_deadline(value: datetime) -> datetime:
    # Les DateTime de SQLite sont restitués sans décalage.
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def _deadline_recipients(now: datetime) -> Select:
    assignment = (
        select(Assignment.id)
        .where(
            Assignment.correspondence_id == Correspondence.id,
            Assignment.organizational_unit_id == Correspondence.responsible_unit_id,
            Assignment.kind == AssignmentKind.RESPONSIBLE,
            Assignment.status == AssignmentStatus.ACTIVE,
            Assignment.purpose == AssignmentPurpose.ACTION,
            or_(Assignment.assigned_user_id.is_(None), Assignment.assigned_user_id == User.id),
        )
        .exists()
    )
    authorized_role = (
        select(UserRoleScope.id)
        .join(Role, Role.id == UserRoleScope.role_id)
        .where(
            UserRoleScope.user_id == User.id,
            UserRoleScope.organizational_unit_id == Correspondence.responsible_unit_id,
            Role.code.in_((RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER)),
        )
        .exists()
    )
    return (
        select(Correspondence.id, Correspondence.reference, Correspondence.due_at, User.id)
        .select_from(Correspondence)
        .join(OrganizationalUnit, OrganizationalUnit.id == Correspondence.responsible_unit_id)
        .join(User, User.organizational_unit_id == OrganizationalUnit.id)
        .where(
            Correspondence.type == CorrespondenceType.INCOMING,
            Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
            Correspondence.due_at <= now + timedelta(hours=24),
            Correspondence.closed_at.is_(None),
            ~reply_submitted(),
            Correspondence.archive_status == "ACTIVE",
            Correspondence.status.not_in(
                (
                    IncomingStatus.CLOSED,
                    IncomingStatus.CLOSED_WITH_REPLY,
                    IncomingStatus.CLOSED_WITHOUT_REPLY,
                    IncomingStatus.CANCELLED,
                )
            ),
            OrganizationalUnit.is_active,
            User.is_active,
            User.keycloak_enabled,
            assignment,
            authorized_role,
        )
        .order_by(Correspondence.id, User.id)
    )


def _delivered_deadlines(session: Session, identifiers: set[UUID]) -> set[str]:
    """Une ancienne clé globale vaut uniquement pour le compte déjà notifié."""
    delivered = set()
    notifications = select(Notification.dedupe_key, Notification.recipient_user_id).where(
        Notification.correspondence_id.in_(identifiers),
        Notification.notification_type.in_(("DUE_SOON", "OVERDUE")),
        Notification.dedupe_key.like("deadline:%"),
    )
    for key, recipient in session.execute(notifications):
        if key.endswith(f":{recipient}"):
            delivered.add(key)
            continue
        try:
            _, kind, identifier, timestamp = key.split(":", 3)
            due = _utc_deadline(datetime.fromisoformat(timestamp))
        except ValueError:
            continue
        delivered.add(f"deadline:{kind}:{identifier}:{due.isoformat()}:{recipient}")
    return delivered


@celery_app.task(acks_late=True, ignore_result=True)
def create_deadline_notifications() -> int:
    engine = _worker_engine(settings.database_url)
    insert = sqlite_insert if engine.dialect.name == "sqlite" else postgres_insert
    now = datetime.now(UTC)
    created = 0
    cursor = None
    recipients = _deadline_recipients(now).limit(DEADLINE_BATCH_SIZE)
    while True:
        # Une transaction par lot. Le rejeu après interruption ignore les lots validés.
        with Session(engine) as session, session.begin():
            query = recipients
            if cursor is not None:
                query = query.where(tuple_(Correspondence.id, User.id) > cursor)
            batch = session.execute(query).all()
            if not batch:
                return created
            cursor = (batch[-1][0], batch[-1][3])
            delivered = _delivered_deadlines(session, {row[0] for row in batch})
            notices = []
            for identifier, reference, due_at, recipient in batch:
                due = _utc_deadline(due_at)
                overdue = due < now
                kind = "OVERDUE" if overdue else "DUE_SOON"
                key = f"deadline:{kind}:{identifier}:{due.isoformat()}:{recipient}"
                if key in delivered:
                    continue
                notices.append(
                    dict(
                        recipient_user_id=recipient,
                        correspondence_id=identifier,
                        notification_type=kind,
                        title="Échéance dépassée" if overdue else "Échéance proche",
                        message=(
                            f"Le courrier {reference} a dépassé son échéance."
                            if overdue
                            else f"Le courrier {reference} arrive à échéance dans les 24 heures."
                        ),
                        dedupe_key=key,
                    )
                )
            if notices:
                # Le contrôle préalable évite les écritures inutiles lors du rejeu.
                # La contrainte unique arbitre deux exécutions simultanées.
                statement = (
                    insert(Notification)
                    .values(notices)
                    .on_conflict_do_nothing(index_elements=[Notification.dedupe_key])
                    .returning(Notification.id)
                )
                created += len(session.scalars(statement).all())
        if len(batch) < DEADLINE_BATCH_SIZE:
            return created
