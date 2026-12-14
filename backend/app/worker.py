from datetime import UTC, datetime, timedelta

from celery import Celery
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.document_services import extract_text, get_storage, normalize_text
from app.models import (
    Assignment,
    AssignmentKind,
    AssignmentStatus,
    Correspondence,
    Document,
    DocumentSecurityStatus,
    Notification,
    OcrStatus,
    Role,
    RoleCode,
    User,
    UserRoleScope,
)

settings = get_settings()
celery_app = Celery("sysgec", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.beat_schedule = {
    "deadline-notifications-every-15-minutes": {
        "task": "app.worker.create_deadline_notifications",
        "schedule": 900.0,
    }
}


def _sync_database_url(url: str) -> str:
    return url.replace("+asyncpg", "").replace("+psycopg", "")


@celery_app.task(bind=True, autoretry_for=(RuntimeError,), retry_backoff=True, max_retries=3)
def process_document_ocr(self, document_id: str) -> str:
    engine = create_engine(_sync_database_url(settings.database_url), pool_pre_ping=True)
    with Session(engine) as session:
        document = session.scalar(
            select(Document).where(Document.id == document_id).with_for_update()
        )
        if not document or document.security_status != DocumentSecurityStatus.CLEAN:
            return "skipped"
        document.ocr_status = OcrStatus.PROCESSING
        session.commit()
        try:
            content = get_storage().get(document.storage_key)
            text = extract_text(
                document.original_filename,
                document.mime_type,
                content,
                settings.ocr_languages,
            )
            document.extracted_text = text
            document.normalized_text = normalize_text(text)
            document.ocr_status = OcrStatus.COMPLETED
            document.failure_reason = None
        except Exception as exc:
            document.ocr_status = OcrStatus.FAILED
            document.failure_reason = str(exc)[:500]
        session.commit()
        return document.ocr_status.value


@celery_app.task
def create_deadline_notifications() -> int:
    engine = create_engine(_sync_database_url(settings.database_url), pool_pre_ping=True)
    now = datetime.now(UTC)
    soon = now + timedelta(hours=24)
    created = 0
    with Session(engine) as session:
        correspondences = session.scalars(
            select(Correspondence).where(
                Correspondence.due_at.is_not(None),
                Correspondence.closed_at.is_(None),
                Correspondence.due_at <= soon,
            )
        ).all()
        for correspondence in correspondences:
            kind = "OVERDUE" if correspondence.due_at < now else "DUE_SOON"
            assignment = session.scalar(
                select(Assignment).where(
                    Assignment.correspondence_id == correspondence.id,
                    Assignment.kind == AssignmentKind.RESPONSIBLE,
                    Assignment.status == AssignmentStatus.ACTIVE,
                )
            )
            recipient_ids = []
            if assignment and assignment.assigned_user_id:
                recipient_ids = [assignment.assigned_user_id]
            elif assignment:
                recipient_ids = list(
                    session.scalars(
                        select(User.id)
                        .join(UserRoleScope, UserRoleScope.user_id == User.id)
                        .join(Role, Role.id == UserRoleScope.role_id)
                        .where(
                            User.is_active.is_(True),
                            UserRoleScope.organizational_unit_id
                            == assignment.organizational_unit_id,
                            Role.code.in_({RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}),
                        )
                    ).all()
                )
            for recipient_id in set(recipient_ids):
                dedupe_key = (
                    f"deadline:{kind}:{correspondence.id}:{correspondence.due_at.isoformat()}"
                )
                if session.scalar(
                    select(Notification.id).where(Notification.dedupe_key == dedupe_key)
                ):
                    continue
                session.add(
                    Notification(
                        recipient_user_id=recipient_id,
                        correspondence_id=correspondence.id,
                        notification_type=kind,
                        title="Échéance dépassée" if kind == "OVERDUE" else "Échéance proche",
                        message=(
                            f"Le courrier {correspondence.reference} a dépassé son échéance."
                            if kind == "OVERDUE"
                            else (
                                f"Le courrier {correspondence.reference} arrive à échéance dans "
                                "24 heures."
                            )
                        ),
                        dedupe_key=dedupe_key,
                    )
                )
                created += 1
        session.commit()
    return created
