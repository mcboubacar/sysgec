import csv
import io
import json
import logging
import uuid
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Annotated, Literal, NamedTuple

import httpx
from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import (
    BigInteger,
    ColumnElement,
    SQLColumnExpression,
    String,
    and_,
    case,
    cast,
    func,
    literal,
    or_,
    select,
    union_all,
    update,
)
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.confidentiality import (
    LEVELS,
    clearance_rank,
    clearance_scope,
    has_clearance,
    qualifying_clearance_roles,
)
from app.config import get_settings
from app.db import engine, get_session
from app.document_services import (
    OCR_MIME_TYPES,
    ClamAVScanner,
    document_key,
    get_storage,
    normalize_text,
    sha256,
    validate_file,
)
from app.keycloak_sessions import (
    KeycloakCandidateCheck,
    ServiceTokenCache,
    check_keycloak_candidate,
)
from app.keywords import keyword_match, list_keywords, replace_keywords
from app.models import (
    Approval,
    ApprovalStatus,
    ArchiveRecord,
    Assignment,
    AssignmentKind,
    AssignmentPurpose,
    AssignmentStatus,
    AuditLog,
    Base,
    ConfidentialityLevel,
    Contact,
    ContributionRequest,
    ContributionStatus,
    Correspondence,
    CorrespondenceLink,
    CorrespondenceParty,
    CorrespondenceType,
    DirectoryContact,
    Dispatch,
    Document,
    DocumentSecurityStatus,
    DocumentVersion,
    DocumentVersionKind,
    IncomingDetails,
    IncomingStatus,
    Instruction,
    Notification,
    NumberingSequence,
    OcrStatus,
    OrganizationalUnit,
    OutgoingDetails,
    OutgoingOrigin,
    Priority,
    Role,
    RoleCode,
    Signature,
    SignatureMode,
    User,
    UserRoleScope,
    WorkflowEvent,
)
from app.notification_services import (
    TERMINAL_STATUSES,
    is_overdue,
    notify_user,
    responsible_recipients,
    users_for_roles,
)
from app.observability import metrics_payload
from app.personal_history import ACTIONS as HISTORY_ACTIONS
from app.personal_history import (
    assignment_label,
    dispatch_label,
    history_query,
    record_event,
    unit_label,
)
from app.registration import StorageUnavailable, valid_signed_deposit
from app.reply_workflow import closing_replies, reply_submitted
from app.schemas import (
    ArchiveCommand,
    ArchivedLink,
    ArchiveListItem,
    ArchiveResponse,
    AssignableUser,
    AssignCommand,
    AuditEntryResponse,
    CloseWithoutReplyCommand,
    ContactInput,
    ContributionComplete,
    ContributionCreate,
    ContributionDetail,
    ContributionResponse,
    CopyAssignmentCommand,
    DashboardSummary,
    DashboardUnitMetric,
    DirectoryContactResponse,
    DispatchOutgoing,
    DocumentListItem,
    DocumentResponse,
    DocumentStatusResponse,
    IncomingCreate,
    IncomingResponse,
    IncomingScanArchiveCommand,
    InstructionCreate,
    KeywordUpdate,
    MeResponse,
    NavigationAccess,
    NotificationResponse,
    OrganizationalUnitCreate,
    OrganizationalUnitResponse,
    OutgoingCreate,
    OutgoingResponse,
    OutgoingTransition,
    OutgoingVersionCreate,
    PersonalHistoryItem,
    RelatedCorrespondence,
    RelationCreate,
    ReopenCommand,
    ReplyNumberCommand,
    RoleScopeResponse,
    SearchResult,
    SignOutgoing,
    TaskResponse,
    TransitionCommand,
    UserContext,
    WorkflowEventResponse,
)
from app.search import SearchFilters, matching_documents, search
from app.security import current_user
from app.security_middleware import (
    MetricsMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if get_settings().app_env == "development" and get_settings().database_url.startswith("sqlite"):
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    try:
        async with httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
            yield {"keycloak_http_client": client, "keycloak_service_tokens": ServiceTokenCache()}
    finally:
        await engine.dispose()


app = FastAPI(title=get_settings().app_name, version="0.1.0", lifespan=lifespan)
settings = get_settings()
allowed_hosts = [host.strip() for host in settings.allowed_hosts.split(",") if host.strip()]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts or ["*"])
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in (settings.cors_origins or settings.frontend_origin).split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, settings=settings)
if settings.metrics_enabled:
    app.add_middleware(MetricsMiddleware)


async def audit(
    session: AsyncSession,
    user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    *,
    metadata: dict[str, str | None] | None = None,
):
    session.add(
        AuditLog(
            actor_user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=json.dumps(metadata, ensure_ascii=False) if metadata else None,
        )
    )


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready", tags=["system"])
async def readiness(session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    try:
        await session.execute(select(1))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Base de données indisponible") from exc
    return {"status": "ready"}


@app.get("/metrics", tags=["system"])
async def metrics() -> Response:
    if not get_settings().metrics_enabled:
        raise HTTPException(status_code=404, detail="Métriques désactivées")
    payload, content_type = metrics_payload()
    return Response(content=payload, media_type=content_type)


INCOMING_GLOBAL_ROLES = {RoleCode.MAIL_OFFICE, RoleCode.ROUTING_AUTHORITY}
TREATMENT_ROLES = {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}
OUTGOING_GLOBAL_ROLES = INCOMING_GLOBAL_ROLES | {RoleCode.APPROVER, RoleCode.SIGNATORY}
ARCHIVE_ROLES = INCOMING_GLOBAL_ROLES | {RoleCode.ARCHIVE_READER}


def _can_treat(user: UserContext) -> bool:
    return bool(user.unit_ids and TREATMENT_ROLES.intersection(user.roles))


def _can_draft(user: UserContext) -> bool:
    return RoleCode.MAIL_OFFICE in user.roles or _can_treat(user)


def _has_task_queue(user: UserContext) -> bool:
    return _can_treat(user) or bool(OUTGOING_GLOBAL_ROLES.intersection(user.roles))


def _navigation_access(user: UserContext) -> NavigationAccess:
    roles = set(user.roles)
    treatment = _can_treat(user)
    return NavigationAccess(
        incoming=bool(roles & INCOMING_GLOBAL_ROLES) or treatment,
        tasks=_has_task_queue(user),
        outgoing=bool(roles & OUTGOING_GLOBAL_ROLES) or treatment,
        archives=bool(roles & ARCHIVE_ROLES),
        search=bool(roles & OUTGOING_GLOBAL_ROLES) or treatment,
        organization=RoleCode.FUNCTIONAL_ADMIN in roles,
        identities=bool(roles & {RoleCode.FUNCTIONAL_ADMIN, RoleCode.SYSTEM_ADMIN}),
        audit=RoleCode.AUDITOR in roles,
    )


@app.get("/api/v1/me", response_model=MeResponse, tags=["auth"])
async def me(
    user: UserContext = Depends(current_user), session: AsyncSession = Depends(get_session)
):
    db_user = await session.scalar(select(User).where(User.oidc_subject == user.subject))
    if not db_user or not db_user.is_active:
        await audit(session, None, "AUTHORIZATION_DENIED", "user", user.subject)
        await session.commit()
        raise HTTPException(status_code=403, detail="Utilisateur non provisionné ou désactivé")
    await audit(session, db_user.id, "AUTHENTICATED", "user", str(db_user.id))
    await session.commit()
    return MeResponse(
        user_id=db_user.id,
        subject=db_user.oidc_subject,
        email=db_user.email,
        display_name=db_user.display_name,
        organizational_unit_id=db_user.organizational_unit_id,
        job_function=db_user.job_function,
        roles=user.roles,
        unit_ids=user.unit_ids,
        access=_navigation_access(user),
        can_create_outgoing=_can_draft(user),
    )


def require_role(*roles: RoleCode, detail: str = "Habilitation insuffisante"):
    async def dependency(
        request: Request,
        user: UserContext = Depends(current_user),
        session: AsyncSession = Depends(get_session),
    ) -> UserContext:
        if not any(role in user.roles for role in roles):
            actor = await _actor(session, user)
            route = request.scope["route"].name
            resource = {"create_unit": "organizational_unit", "list_archive": "archive"}.get(
                route, "correspondence"
            )
            try:
                identifier = str(uuid.UUID(request.path_params["correspondence_id"]))
            except (KeyError, ValueError):
                identifier = None
            await audit(
                session,
                actor.id,
                f"{route.upper()}_DENIED",
                resource,
                identifier,
            )
            await session.commit()
            raise HTTPException(status_code=403, detail=detail)
        identifier = request.path_params.get("correspondence_id")
        if identifier is not None:
            level = await session.scalar(
                select(Correspondence.confidentiality).where(Correspondence.id == identifier)
            )
            if level is not None and not has_clearance(user, level):
                actor = await _actor(session, user)
                await audit(
                    session,
                    actor.id,
                    "CONFIDENTIALITY_ACCESS_DENIED",
                    "correspondence",
                    str(identifier),
                )
                await session.commit()
                raise HTTPException(
                    status_code=403, detail="Habilitation de confidentialité insuffisante"
                )
        return user

    return dependency


@app.post(
    "/api/v1/organization/units",
    response_model=OrganizationalUnitResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["organization"],
)
async def create_unit(
    payload: OrganizationalUnitCreate,
    user: UserContext = Depends(require_role(RoleCode.FUNCTIONAL_ADMIN)),
    session: AsyncSession = Depends(get_session),
):
    parent = None
    if payload.parent_id:
        parent = await session.get(OrganizationalUnit, payload.parent_id)
        if not parent or not parent.is_active:
            raise HTTPException(status_code=400, detail="Entité parente introuvable ou inactive")
        if parent.level >= 5:
            raise HTTPException(status_code=400, detail="La hiérarchie est limitée à cinq niveaux")
    unit = OrganizationalUnit(
        name=payload.name,
        code=payload.code,
        parent_id=payload.parent_id,
        level=(parent.level + 1 if parent else 1),
    )
    session.add(unit)
    await session.flush()
    await audit(session, None, "ORGANIZATIONAL_UNIT_CREATED", "organizational_unit", str(unit.id))
    await session.commit()
    await session.refresh(unit)
    return unit


@app.get(
    "/api/v1/organization/units",
    response_model=list[OrganizationalUnitResponse],
    tags=["organization"],
)
async def list_units(
    user: UserContext = Depends(current_user), session: AsyncSession = Depends(get_session)
):
    units = list(
        (
            await session.scalars(select(OrganizationalUnit).where(OrganizationalUnit.is_active))
        ).all()
    )
    await audit(session, None, "ORGANIZATIONAL_UNITS_READ", "organizational_unit")
    await session.commit()
    return units


def _can_read_directory(user: UserContext) -> bool:
    return _can_draft(user) or RoleCode.FUNCTIONAL_ADMIN in user.roles


async def _directory_reader(session: AsyncSession, user: UserContext) -> User:
    actor = await _actor(session, user)
    if not _can_read_directory(user):
        await audit(session, actor.id, "DIRECTORY_READ_DENIED", "directory_contact")
        await session.commit()
        raise HTTPException(status_code=403, detail="Accès au répertoire refusé")
    return actor


@app.get(
    "/api/v1/directory/contacts",
    response_model=list[DirectoryContactResponse],
    tags=["directory"],
)
async def list_directory_contacts(
    q: str = Query(default="", max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _directory_reader(session, user)
    statement = select(DirectoryContact)
    if q.strip():
        pattern = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        statement = statement.where(
            or_(DirectoryContact.name.ilike(f"%{pattern}%", escape="\\"),
                DirectoryContact.organization.ilike(f"%{pattern}%", escape="\\"))
        )
    contacts = list(
        (
            await session.scalars(
                statement.order_by(DirectoryContact.name, DirectoryContact.id)
                .offset(offset)
                .limit(limit)
            )
        ).all()
    )
    await audit(session, actor.id, "DIRECTORY_LISTED", "directory_contact")
    await session.commit()
    return contacts


@app.get(
    "/api/v1/directory/contacts/{contact_id}",
    response_model=DirectoryContactResponse,
    tags=["directory"],
)
async def get_directory_contact(
    contact_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _directory_reader(session, user)
    contact = await session.get(DirectoryContact, contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact introuvable")
    await audit(session, actor.id, "DIRECTORY_CONTACT_READ", "directory_contact", str(contact_id))
    await session.commit()
    return contact


@app.post(
    "/api/v1/directory/contacts",
    response_model=DirectoryContactResponse,
    status_code=201,
    tags=["directory"],
)
async def create_directory_contact(
    payload: ContactInput,
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE, RoleCode.FUNCTIONAL_ADMIN)),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    contact = DirectoryContact(**payload.model_dump())
    session.add(contact)
    await session.flush()
    await audit(
        session, actor.id, "DIRECTORY_CONTACT_CREATED", "directory_contact", str(contact.id)
    )
    await session.commit()
    await session.refresh(contact)
    return contact


@app.put(
    "/api/v1/directory/contacts/{contact_id}",
    response_model=DirectoryContactResponse,
    tags=["directory"],
)
async def update_directory_contact(
    contact_id: uuid.UUID,
    payload: ContactInput,
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE, RoleCode.FUNCTIONAL_ADMIN)),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    contact = await session.get(DirectoryContact, contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact introuvable")
    for field, value in payload.model_dump().items():
        setattr(contact, field, value)
    await audit(
        session, actor.id, "DIRECTORY_CONTACT_UPDATED", "directory_contact", str(contact.id)
    )
    await session.commit()
    await session.refresh(contact)
    return contact


def _party_payload(contact: Contact, role: str) -> dict:
    return {
        "role": role,
        "contact": {
            "name": contact.name,
            "organization": contact.organization,
            "email": contact.email,
            "phone": contact.phone,
        },
    }


async def _incoming_response(
    session: AsyncSession, correspondence: Correspondence
) -> IncomingResponse:
    details = await session.scalar(
        select(IncomingDetails).where(IncomingDetails.correspondence_id == correspondence.id)
    )
    parties = list(
        (
            await session.execute(
                select(CorrespondenceParty, Contact)
                .join(Contact, Contact.id == CorrespondenceParty.contact_id)
                .where(CorrespondenceParty.correspondence_id == correspondence.id)
            )
        ).all()
    )
    sender = next((contact for party, contact in parties if party.role == "SENDER"), None)
    if not details or not sender:
        raise HTTPException(status_code=500, detail="Courrier arrivé incohérent")
    return IncomingResponse(
        id=correspondence.id,
        type=correspondence.type,
        reference=correspondence.reference,
        subject=correspondence.subject,
        summary=correspondence.summary,
        letter_date=correspondence.letter_date,
        registered_at=correspondence.registered_at,
        received_at=details.received_at,
        external_reference=details.external_reference,
        channel=details.channel,
        priority=correspondence.priority,
        confidentiality=correspondence.confidentiality,
        status=correspondence.status,
        archive_status=correspondence.archive_status,
        responsible_unit_id=correspondence.responsible_unit_id,
        due_at=correspondence.due_at,
        closure_reason=correspondence.closure_reason,
        row_version=correspondence.row_version,
        scanned_at=details.scanned_at,
        scan_archived_at=details.scan_archived_at,
        scan_document_id=details.scan_document_id,
        sender=_party_payload(sender, "SENDER"),
        recipients=[
            _party_payload(contact, party.role)
            for party, contact in parties
            if party.role == "RECIPIENT"
        ],
    )


async def _commit_incoming(
    session: AsyncSession, correspondence: Correspondence
) -> IncomingResponse:
    await session.flush()
    response = await _incoming_response(session, correspondence)
    await session.commit()
    return response


@app.post(
    "/api/v1/incoming",
    response_model=IncomingResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["incoming"],
)
async def create_incoming(
    payload: IncomingCreate,
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE)),
    session: AsyncSession = Depends(get_session),
):
    if not has_clearance(user, payload.confidentiality):
        actor = await _actor(session, user)
        await audit(session, actor.id, "INCOMING_CREATE_DENIED", "correspondence")
        await session.commit()
        raise HTTPException(status_code=403, detail="Habilitation de confidentialité insuffisante")
    if payload.received_at.tzinfo is None:
        raise HTTPException(status_code=422, detail="received_at doit inclure un fuseau horaire")
    db_user = await session.scalar(select(User).where(User.oidc_subject == user.subject))
    if not db_user or not db_user.is_active:
        raise HTTPException(status_code=403, detail="Utilisateur non provisionné ou désactivé")
    followed = None
    if payload.follow_up_to_id is not None:
        followed = await session.scalar(
            select(Correspondence).where(
                Correspondence.id == payload.follow_up_to_id,
                Correspondence.type == CorrespondenceType.INCOMING,
                _link_read_scope(user, db_user),
            )
        )
        if followed is None:
            await audit(
                session,
                db_user.id,
                "FOLLOW_UP_CREATE_DENIED",
                "correspondence",
                str(payload.follow_up_to_id),
            )
            await session.commit()
            raise HTTPException(status_code=404, detail="Courrier suivi introuvable")
        if followed.status not in {
            IncomingStatus.CLOSED_WITH_REPLY,
            IncomingStatus.CLOSED_WITHOUT_REPLY,
            IncomingStatus.CLOSED,
        }:
            await audit(
                session,
                db_user.id,
                "FOLLOW_UP_CREATE_REJECTED",
                "correspondence",
                str(followed.id),
                metadata={"reason": "source_not_closed"},
            )
            await session.commit()
            raise HTTPException(status_code=409, detail="Le courrier suivi n'est pas clôturé")
        if LEVELS.index(payload.confidentiality) < LEVELS.index(followed.confidentiality):
            await audit(
                session,
                db_user.id,
                "FOLLOW_UP_CREATE_REJECTED",
                "correspondence",
                str(followed.id),
                metadata={"reason": "confidentiality_downgrade"},
            )
            await session.commit()
            raise HTTPException(
                status_code=422,
                detail="Le suivi ne peut pas avoir un niveau de confidentialité inférieur",
            )
    reference = await _next_official_number(session, settings.incoming_number_prefix)
    correspondence = Correspondence(
        type=CorrespondenceType.INCOMING,
        reference=reference,
        subject=payload.subject,
        summary=payload.summary,
        letter_date=payload.letter_date,
        priority=payload.priority,
        confidentiality=payload.confidentiality,
        status=IncomingStatus.REGISTERED,
        created_by=db_user.id,
    )
    session.add(correspondence)
    await session.flush()
    session.add(
        IncomingDetails(
            correspondence_id=correspondence.id,
            external_reference=payload.external_reference,
            received_at=payload.received_at,
            channel=payload.channel,
        )
    )
    contacts = [
        (payload.sender, "SENDER"),
        *[(recipient, "RECIPIENT") for recipient in payload.recipients],
    ]
    for contact_payload, role in contacts:
        contact = Contact(**contact_payload.model_dump())
        session.add(contact)
        await session.flush()
        session.add(
            CorrespondenceParty(
                correspondence_id=correspondence.id, contact_id=contact.id, role=role
            )
        )
    record_event(session, correspondence, db_user, "REGISTERED", new_status="REGISTERED")
    if followed is not None:
        session.add(
            CorrespondenceLink(
                source_id=correspondence.id,
                target_id=followed.id,
                relation="FOLLOW_UP_TO",
                created_by=db_user.id,
            )
        )
        correspondence.row_version += 1
        record_event(session, correspondence, db_user, "CORRESPONDENCE_LINKED")
        await audit(
            session, db_user.id, "CORRESPONDENCE_LINKED", "correspondence", str(correspondence.id)
        )
    await audit(
        session, db_user.id, "INCOMING_REGISTERED", "correspondence", str(correspondence.id)
    )
    return await _commit_incoming(session, correspondence)


def _addressed_by_routing(
    correspondence_id: SQLColumnExpression[uuid.UUID], user: UserContext, actor: User
) -> ColumnElement[bool]:
    return (
        select(Assignment.id)
        .where(
            Assignment.correspondence_id == correspondence_id,
            Assignment.kind.in_((AssignmentKind.RESPONSIBLE, AssignmentKind.COPY)),
            Assignment.status.in_((AssignmentStatus.ACTIVE, AssignmentStatus.COMPLETED)),
            Assignment.organizational_unit_id.in_(user.unit_ids),
            or_(Assignment.assigned_user_id.is_(None), Assignment.assigned_user_id == actor.id),
        )
        .exists()
    )


def _named_assignment(user: UserContext, actor: User) -> ColumnElement[bool]:
    return (
        select(Assignment.id)
        .where(
            Assignment.correspondence_id == Correspondence.id,
            Assignment.kind.in_((AssignmentKind.RESPONSIBLE, AssignmentKind.COPY)),
            Assignment.status == AssignmentStatus.ACTIVE,
            Assignment.organizational_unit_id.in_(user.unit_ids),
            Assignment.assigned_user_id == actor.id,
        )
        .exists()
    )


def _outgoing_scope(user: UserContext, actor: User, *, include_tasks: bool) -> ColumnElement[bool]:
    """Une réponse appartient à son auteur, indépendamment des destinataires de l'arrivée."""
    global_role = bool(OUTGOING_GLOBAL_ROLES.intersection(user.roles))
    if not global_role and not _can_treat(user):
        return literal(False)
    personal = Correspondence.created_by == actor.id
    if include_tasks and global_role:
        return and_(
            clearance_scope(user),
            or_(personal, *(condition for condition, _ in _workflow_task_cases(user, actor))),
        )
    return and_(clearance_scope(user), personal)


def _readable_correspondence(user: UserContext, actor: User) -> ColumnElement[bool]:
    """Périmètre de lecture commun à l’historique, aux pièces et à la recherche."""
    incoming = Correspondence.type == CorrespondenceType.INCOMING
    conditions = [
        and_(
            Correspondence.type == CorrespondenceType.OUTGOING,
            _outgoing_scope(user, actor, include_tasks=True),
        )
    ]
    if INCOMING_GLOBAL_ROLES.intersection(user.roles):
        conditions.append(incoming)
    elif _can_treat(user):
        conditions.append(
            and_(
                incoming,
                or_(
                    and_(
                        Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
                        _addressed_by_routing(Correspondence.id, user, actor),
                    ),
                    and_(
                        Correspondence.confidentiality != ConfidentialityLevel.NORMAL,
                        _named_assignment(user, actor),
                    ),
                ),
            )
        )
    return and_(clearance_scope(user), or_(*conditions))


async def _can_read_correspondence(
    session: AsyncSession, user: UserContext, actor: User, identifier: uuid.UUID
) -> bool:
    query = select(Correspondence.id).where(
        Correspondence.id == identifier, _readable_correspondence(user, actor)
    )
    return await session.scalar(query) is not None


REPLY_CREATION_STATES = (IncomingStatus.IN_PROGRESS, IncomingStatus.PENDING_REPLY)


def _responsible_assignment(
    user: UserContext, actor: User, *, include_completed: bool = False
) -> ColumnElement[bool]:
    statuses = [AssignmentStatus.ACTIVE]
    if include_completed:
        statuses.append(AssignmentStatus.COMPLETED)
    return (
        select(Assignment.id)
        .where(
            Assignment.correspondence_id == Correspondence.id,
            Assignment.kind == AssignmentKind.RESPONSIBLE,
            Assignment.status.in_(statuses),
            Assignment.purpose == AssignmentPurpose.ACTION,
            Assignment.organizational_unit_id == Correspondence.responsible_unit_id,
            Assignment.organizational_unit_id.in_(user.unit_ids),
            or_(Assignment.assigned_user_id.is_(None), Assignment.assigned_user_id == actor.id),
            or_(
                Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
                Assignment.assigned_user_id == actor.id,
            ),
            or_(
                Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
                Assignment.status == AssignmentStatus.ACTIVE,
            ),
        )
        .exists()
    )


async def _has_responsibility(
    session: AsyncSession,
    user: UserContext,
    actor: User,
    incoming: Correspondence,
    *,
    include_completed: bool = False,
) -> bool:
    if (
        not _can_treat(user)
        or incoming.responsible_unit_id not in user.unit_ids
        or not has_clearance(user, incoming.confidentiality)
    ):
        return False
    authorized = select(Correspondence.id).where(
        Correspondence.id == incoming.id,
        _responsible_assignment(user, actor, include_completed=include_completed),
    )
    return await session.scalar(authorized) is not None


async def _can_handle_incoming(
    session: AsyncSession, user: UserContext, actor: User, incoming: Correspondence
) -> bool:
    if not await _has_responsibility(session, user, actor, incoming):
        return False
    if incoming.status not in (IncomingStatus.PENDING_REPLY, IncomingStatus.CLOSED_WITH_REPLY):
        return True
    return not await _reply_handed_off(session, incoming.id)


async def _reply_handed_off(session: AsyncSession, incoming_id: uuid.UUID) -> bool:
    query = select(Correspondence.id).where(Correspondence.id == incoming_id, reply_submitted())
    return await session.scalar(query) is not None


@app.get("/api/v1/incoming", response_model=list[IncomingResponse], tags=["incoming"])
async def list_incoming(
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    etat: IncomingStatus | None = None,
    priority: Priority | None = None,
    vue: Literal["personnel", "entite"] = "personnel",
):
    actor = await _actor(session, user)
    if not (_can_treat(user) or INCOMING_GLOBAL_ROLES.intersection(user.roles)):
        await audit(session, actor.id, "INCOMING_LIST_DENIED", "correspondence")
        await session.commit()
        raise HTTPException(status_code=403, detail="Habilitation courrier entrant insuffisante")
    conditions = [
        Correspondence.type == CorrespondenceType.INCOMING,
        clearance_scope(user),
    ]
    if vue == "entite":
        if not _can_treat(user):
            await audit(session, actor.id, "INCOMING_UNIT_LIST_DENIED", "correspondence")
            await session.commit()
            raise HTTPException(status_code=403, detail="Vue de l’unité non autorisée")
        conditions.append(Correspondence.responsible_unit_id.in_(user.unit_ids))
    if not INCOMING_GLOBAL_ROLES.intersection(user.roles):
        conditions.append(
            or_(
                and_(
                    Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
                    _addressed_by_routing(Correspondence.id, user, actor),
                ),
                and_(
                    Correspondence.confidentiality != ConfidentialityLevel.NORMAL,
                    _named_assignment(user, actor),
                ),
            )
        )
    if etat is not None:
        conditions.append(Correspondence.status == etat)
    if priority is not None:
        conditions.append(Correspondence.priority == priority)
    query = (
        select(Correspondence)
        .where(and_(*conditions))
        .order_by(Correspondence.registered_at.desc(), Correspondence.id.desc())
        .offset(offset)
        .limit(limit)
    )
    correspondences = list((await session.scalars(query)).all())
    result = [
        await _incoming_response(session, correspondence) for correspondence in correspondences
    ]
    await audit(
        session,
        actor.id,
        "INCOMING_UNIT_LISTED" if vue == "entite" else "INCOMING_LISTED",
        "correspondence",
    )
    await session.commit()
    return result


def _registered_replies(user: UserContext, actor: User):
    return (
        select(OutgoingDetails)
        .join(Correspondence, Correspondence.id == OutgoingDetails.correspondence_id)
        .where(
            Correspondence.type == CorrespondenceType.OUTGOING,
            Correspondence.created_by == actor.id,
            Correspondence.status.in_(
                [IncomingStatus.REGISTERED, IncomingStatus.DISPATCHED, IncomingStatus.CLOSED]
            ),
            clearance_scope(user),
            or_(
                Correspondence.responsible_unit_id.is_(None),
                Correspondence.responsible_unit_id.in_(user.unit_ids),
            ),
            OutgoingDetails.origin == OutgoingOrigin.REPLY,
            OutgoingDetails.official_number.is_not(None),
        )
    )


@app.get(
    "/api/v1/correspondences/{correspondence_id}",
    response_model=IncomingResponse,
    tags=["correspondences"],
)
async def get_correspondence(
    correspondence_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await session.get(Correspondence, correspondence_id)
    if not correspondence or correspondence.type != CorrespondenceType.INCOMING:
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    actor = await _actor(session, user)
    if not await _can_read_correspondence(session, user, actor, correspondence_id):
        await audit(
            session, actor.id, "INCOMING_READ_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Accès au courrier entrant refusé")
    result = await _incoming_response(session, correspondence)
    result.can_handle = await _can_handle_incoming(session, user, actor, correspondence)
    if (
        RoleCode.ROUTING_AUTHORITY in user.roles
        and correspondence.status == IncomingStatus.ASSIGNED
    ):
        result.needs_routing_repair = bool(
            await session.scalar(
                select(Correspondence.id).where(
                    Correspondence.id == correspondence.id, _legacy_information()
                )
            )
        )
    result.can_create_reply = result.can_handle and correspondence.status in REPLY_CREATION_STATES
    result.can_read_contributions = result.can_handle or await _has_responsibility(
        session, user, actor, correspondence, include_completed=True
    )
    replies = await session.scalars(
        _registered_replies(user, actor)
        .join(
            CorrespondenceLink,
            CorrespondenceLink.source_id == OutgoingDetails.correspondence_id,
        )
        .where(
            CorrespondenceLink.target_id == correspondence.id,
            CorrespondenceLink.relation == "REPLY_TO",
        )
        .order_by(OutgoingDetails.official_number)
    )
    result.linked_reply_numbers = [
        reply.official_number for reply in replies if reply.official_number is not None
    ]
    if RoleCode.MAIL_OFFICE in user.roles and correspondence.status == IncomingStatus.PENDING_REPLY:
        numbers = closing_replies(
            correspondence.id, actor.id, LEVELS[: clearance_rank(user) + 1]
        ).with_only_columns(OutgoingDetails.official_number)
        result.closing_reply_numbers = list(
            await session.scalars(numbers.order_by(OutgoingDetails.official_number))
        )
    await audit(session, actor.id, "INCOMING_READ", "correspondence", str(correspondence.id))
    await session.commit()
    return result


async def _actor(session: AsyncSession, user: UserContext) -> User:
    db_user = await session.scalar(select(User).where(User.oidc_subject == user.subject))
    if not db_user or not db_user.is_active:
        raise HTTPException(status_code=403, detail="Utilisateur non provisionné ou désactivé")
    return db_user


async def _admin_reader(
    session: AsyncSession, user: UserContext, role: RoleCode, resource: str
) -> User:
    actor = await _actor(session, user)
    if role not in user.roles:
        await audit(session, actor.id, "ADMIN_READ_DENIED", resource)
        await session.commit()
        raise HTTPException(status_code=403, detail="Habilitation d’administration insuffisante")
    return actor


@app.get("/api/v1/admin/role-scopes", response_model=list[RoleScopeResponse], tags=["admin"])
async def list_role_scopes(
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[RoleScopeResponse]:
    actor = await _admin_reader(session, user, RoleCode.FUNCTIONAL_ADMIN, "role_scope")
    query = (
        select(UserRoleScope.id, User.display_name, Role.code, OrganizationalUnit.name)
        .select_from(UserRoleScope)
        .join(User, User.id == UserRoleScope.user_id)
        .join(Role, Role.id == UserRoleScope.role_id)
        .outerjoin(
            OrganizationalUnit, OrganizationalUnit.id == UserRoleScope.organizational_unit_id
        )
        .where(User.is_active, User.keycloak_enabled)
        .order_by(User.display_name, Role.code, UserRoleScope.id)
        .offset(offset)
        .limit(limit)
    )
    rows = (await session.execute(query)).all()
    await audit(session, actor.id, "ROLE_SCOPES_LISTED", "role_scope")
    await session.commit()
    return [
        RoleScopeResponse(id=id, display_name=name, role=role, unit_name=unit)
        for id, name, role, unit in rows
    ]


@app.get("/api/v1/admin/audit", response_model=list[AuditEntryResponse], tags=["admin"])
async def list_audit(
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[AuditEntryResponse]:
    actor = await _admin_reader(session, user, RoleCode.AUDITOR, "audit_log")
    query = (
        select(AuditLog)
        .where(AuditLog.action != "AUDIT_LISTED")
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(offset)
        .limit(limit)
    )
    result = [
        AuditEntryResponse.model_validate(entry) for entry in (await session.scalars(query)).all()
    ]
    await audit(session, actor.id, "AUDIT_LISTED", "audit_log")
    await session.commit()
    return result


@app.get(
    "/api/v1/correspondences/{correspondence_id}/history",
    response_model=list[WorkflowEventResponse],
    tags=["correspondences"],
)
async def list_correspondence_history(
    correspondence_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    """Lister les événements de workflow dans l’ordre chronologique."""
    actor = await _actor(session, user)
    correspondence = await session.get(Correspondence, correspondence_id)
    if correspondence is None:
        raise HTTPException(status_code=404, detail="Courrier introuvable")

    allowed = await _can_read_correspondence(session, user, actor, correspondence_id)
    if not allowed:
        await audit(
            session, actor.id, "WORKFLOW_HISTORY_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Historique du courrier non autorisé")

    events = await session.scalars(
        select(WorkflowEvent)
        .where(WorkflowEvent.correspondence_id == correspondence_id)
        .where(
            WorkflowEvent.action.not_in(
                (
                    "KEYWORDS_UPDATED",
                    "INCOMING_SCAN_ARCHIVED",
                    "DEMO_REGISTERED",
                    "DEMO_SCAN_REPAIRED",
                    "DEMO_FALSE_SIGNATURE_CORRECTED",
                )
            )
        )
        .order_by(WorkflowEvent.created_at, WorkflowEvent.id)
        .offset(offset)
        .limit(limit)
    )
    result = [WorkflowEventResponse.model_validate(event) for event in events]
    await audit(
        session, actor.id, "WORKFLOW_HISTORY_READ", "correspondence", str(correspondence_id)
    )
    await session.commit()
    return result


def _visible_task_filters(user: UserContext, actor: User) -> tuple[ColumnElement[bool], ...]:
    return (
        Assignment.status == AssignmentStatus.ACTIVE,
        Assignment.purpose == AssignmentPurpose.ACTION,
        Assignment.organizational_unit_id.in_(user.unit_ids),
        or_(Assignment.assigned_user_id.is_(None), Assignment.assigned_user_id == actor.id),
        or_(
            Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
            Assignment.assigned_user_id == actor.id,
        ),
        Correspondence.type == CorrespondenceType.INCOMING,
        clearance_scope(user),
    )


def _legacy_information() -> ColumnElement[bool]:
    """Ancien dossier affecté pour information sans responsable pour action."""
    return (
        select(Assignment.id)
        .where(
            Assignment.correspondence_id == Correspondence.id,
            Assignment.organizational_unit_id == Correspondence.responsible_unit_id,
            Assignment.kind == AssignmentKind.RESPONSIBLE,
            Assignment.status == AssignmentStatus.ACTIVE,
            Assignment.purpose == AssignmentPurpose.INFORMATION,
        )
        .correlate(Correspondence)
        .exists()
    )


def _workflow_task_cases(user: UserContext, actor: User) -> list[tuple[ColumnElement[bool], str]]:
    roles = set(user.roles)
    incoming = Correspondence.type == CorrespondenceType.INCOMING
    outgoing = Correspondence.type == CorrespondenceType.OUTGOING
    current = Correspondence.status
    registered_incoming = and_(incoming, current == IncomingStatus.REGISTERED)
    scanned = (
        select(IncomingDetails.correspondence_id)
        .where(
            IncomingDetails.correspondence_id == Correspondence.id,
            IncomingDetails.scan_archived_at.is_not(None),
            IncomingDetails.scan_document_id.is_not(None),
        )
        .exists()
    )
    cases: list[tuple[ColumnElement[bool], str]] = []
    if RoleCode.MAIL_OFFICE in roles:
        cases.extend(
            [
                (and_(registered_incoming, ~scanned), "SCAN"),
                (and_(outgoing, current == IncomingStatus.SIGNED), "REGISTRATION"),
                (and_(outgoing, current == IncomingStatus.REGISTERED), "DISPATCH"),
                (and_(outgoing, current == IncomingStatus.DISPATCHED), "CLOSURE"),
            ]
        )
    if RoleCode.ROUTING_AUTHORITY in roles:
        cases.extend(
            [
                (and_(registered_incoming, scanned), "SUBMIT_ROUTING"),
                (
                    and_(
                        incoming,
                        or_(
                            current == IncomingStatus.PENDING_ROUTING,
                            and_(current == IncomingStatus.ASSIGNED, _legacy_information()),
                        ),
                    ),
                    "ROUTING",
                ),
            ]
        )
    if _can_draft(user):
        cases.append(
            (
                and_(
                    outgoing,
                    Correspondence.created_by == actor.id,
                    or_(
                        RoleCode.MAIL_OFFICE in roles,
                        Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
                    ),
                    current.in_((IncomingStatus.DRAFT, IncomingStatus.RETURNED)),
                ),
                "DRAFTING",
            )
        )
    if RoleCode.APPROVER in roles:
        cases.extend(
            [
                (and_(outgoing, current == IncomingStatus.PENDING_APPROVAL), "APPROVAL"),
                (and_(outgoing, current == IncomingStatus.APPROVED), "REQUEST_SIGNATURE"),
            ]
        )
    if RoleCode.SIGNATORY in roles:
        cases.append((and_(outgoing, current == IncomingStatus.PENDING_SIGNATURE), "SIGNATURE"))
    if RoleCode.MAIL_OFFICE in roles:
        cases.append(
            (
                and_(
                    incoming,
                    current == IncomingStatus.PENDING_REPLY,
                    closing_replies(
                        Correspondence.id, actor.id, LEVELS[: clearance_rank(user) + 1]
                    ).exists(),
                ),
                "CLOSE_WITH_REPLY",
            )
        )
        cases.append(
            (
                and_(
                    current.in_(
                        (
                            IncomingStatus.CLOSED,
                            IncomingStatus.CLOSED_WITH_REPLY,
                            IncomingStatus.CLOSED_WITHOUT_REPLY,
                        )
                    ),
                    or_(
                        Correspondence.archive_status == "ACTIVE",
                        and_(
                            Correspondence.archive_status == "REOPENED",
                            select(ArchiveRecord.id)
                            .where(
                                ArchiveRecord.correspondence_id == Correspondence.id,
                                ArchiveRecord.reopened_at.is_not(None),
                            )
                            .exists(),
                        ),
                    ),
                ),
                "ARCHIVAL",
            )
        )
    return [(and_(clearance_scope(user), condition), label) for condition, label in cases]


@app.get("/api/v1/tasks/me", response_model=list[TaskResponse], tags=["tasks"])
async def list_my_tasks(
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[TaskResponse]:
    """Lister les interventions en attente pour les rôles et affectations du compte courant."""
    actor = await _actor(session, user)
    if not _has_task_queue(user):
        await audit(session, actor.id, "MY_TASKS_DENIED", "tasks")
        await session.commit()
        raise HTTPException(status_code=403, detail="Habilitation d’intervention insuffisante")

    open_contribution = (
        select(ContributionRequest.id)
        .where(
            ContributionRequest.correspondence_id == Assignment.correspondence_id,
            ContributionRequest.target_unit_id == Assignment.organizational_unit_id,
            ContributionRequest.status == ContributionStatus.REQUESTED,
        )
        .exists()
    )
    correspondence_fields = (
        Correspondence.id.label("correspondence_id"),
        Correspondence.type.label("correspondence_type"),
        Correspondence.reference,
        Correspondence.subject,
        Correspondence.status,
        Correspondence.priority,
    )
    sources = []
    if _can_treat(user):
        sources.append(
            select(
                Assignment.id.label("assignment_id"),
                *correspondence_fields,
                cast(Assignment.kind, String).label("kind"),
                Assignment.assigned_at,
                Assignment.due_at,
            )
            .join(Correspondence, Correspondence.id == Assignment.correspondence_id)
            .where(
                *_visible_task_filters(user, actor),
                or_(
                    and_(
                        Assignment.kind == AssignmentKind.RESPONSIBLE,
                        Correspondence.responsible_unit_id == Assignment.organizational_unit_id,
                        ~reply_submitted(),
                        Correspondence.status.in_(
                            (
                                IncomingStatus.ASSIGNED,
                                IncomingStatus.IN_PROGRESS,
                                IncomingStatus.PENDING_REPLY,
                            )
                        ),
                    ),
                    and_(
                        Assignment.kind == AssignmentKind.CONTRIBUTION,
                        Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
                        Correspondence.status == IncomingStatus.PENDING_CONTRIBUTION,
                        open_contribution,
                    ),
                ),
            )
        )
    cases = _workflow_task_cases(user, actor)
    if cases:
        sources.append(
            select(
                literal(None, type_=Assignment.id.type).label("assignment_id"),
                *correspondence_fields,
                case(*cases).label("kind"),
                Correspondence.updated_at.label("assigned_at"),
                Correspondence.due_at,
            ).where(or_(*(condition for condition, _ in cases)))
        )
    rows = (union_all(*sources) if len(sources) > 1 else sources[0]).subquery()
    query = (
        select(rows)
        .order_by(
            rows.c.due_at.asc().nulls_last(),
            rows.c.assigned_at,
            rows.c.assignment_id,
            rows.c.correspondence_id,
        )
        .offset(offset)
        .limit(limit)
    )
    tasks = [TaskResponse.model_validate(row) for row in (await session.execute(query)).mappings()]
    await audit(session, actor.id, "MY_TASKS_READ", "tasks")
    await session.commit()
    return tasks


@app.get("/api/v1/tasks/me/history", response_model=list[PersonalHistoryItem], tags=["tasks"])
async def list_my_history(
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0, le=2_147_483_647),
    limit: int = Query(default=50, ge=1, le=100),
    date_from: date | None = None,
    date_to: date | None = None,
    reference: str | None = Query(default=None, max_length=100),
    action: str | None = Query(default=None, max_length=100),
    destination: str | None = Query(default=None, max_length=300),
) -> list[PersonalHistoryItem]:
    """Interventions réalisées par l'utilisateur, par journées UTC inclusives."""
    actor = await _actor(session, user)
    if not _has_task_queue(user):
        await audit(session, actor.id, "MY_HISTORY_DENIED", "tasks")
        await session.commit()
        raise HTTPException(status_code=403, detail="Accès à l’historique personnel refusé")
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="La période est inversée")
    if action and action not in HISTORY_ACTIONS:
        raise HTTPException(status_code=422, detail="Type de traitement inconnu")
    query = history_query(
        user,
        actor,
        _readable_correspondence(user, actor),
        date_from=date_from,
        date_to=date_to,
        reference=reference.strip() if reference else None,
        action=action,
        destination=destination.strip() if destination else None,
        offset=offset,
        limit=limit,
    )
    rows = (await session.execute(query)).mappings()
    result = [PersonalHistoryItem.model_validate(row) for row in rows]
    await audit(session, actor.id, "MY_HISTORY_READ", "tasks")
    await session.commit()
    return result


async def _notify_recipients(
    session: AsyncSession,
    recipient_ids: list[uuid.UUID],
    notification_type: str,
    title: str,
    message: str,
    correspondence_id: uuid.UUID | None = None,
) -> None:
    for recipient_id in set(recipient_ids):
        await notify_user(
            session,
            recipient_id,
            notification_type,
            title,
            message,
            correspondence_id,
        )


async def _locked_incoming(session: AsyncSession, correspondence_id: uuid.UUID) -> Correspondence:
    correspondence = await session.scalar(
        select(Correspondence)
        .where(
            Correspondence.id == correspondence_id,
            Correspondence.type == CorrespondenceType.INCOMING,
        )
        .with_for_update()
    )
    if not correspondence:
        raise HTTPException(status_code=404, detail="Courrier arrivé introuvable")
    return correspondence


async def _is_descendant_or_same(
    session: AsyncSession, candidate_id: uuid.UUID, ancestor_ids: list[uuid.UUID]
) -> bool:
    current = await session.get(OrganizationalUnit, candidate_id)
    visited: set[uuid.UUID] = set()
    while current and current.id not in visited:
        if current.id in ancestor_ids:
            return True
        visited.add(current.id)
        current = (
            await session.get(OrganizationalUnit, current.parent_id) if current.parent_id else None
        )
    return False


async def _ensure_routing_target(
    session: AsyncSession,
    user: UserContext,
    target: OrganizationalUnit,
    correspondence_id: uuid.UUID,
) -> None:
    if not user.unit_ids:
        return
    if not await _is_descendant_or_same(session, target.id, user.unit_ids):
        actor = await _actor(session, user)
        await audit(
            session, actor.id, "ROUTING_TARGET_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(
            status_code=403,
            detail="Le courrier ne peut être orienté que vers une entité rattachée au périmètre",
        )


async def _ensure_routing_clearance(
    session: AsyncSession, user: UserContext, correspondence: Correspondence
) -> None:
    if has_clearance(user, correspondence.confidentiality):
        return
    actor = await _actor(session, user)
    await audit(
        session,
        actor.id,
        "ROUTING_CONFIDENTIALITY_DENIED",
        "correspondence",
        str(correspondence.id),
    )
    await session.commit()
    raise HTTPException(status_code=403, detail="Habilitation de confidentialité insuffisante")


def _check_version(correspondence: Correspondence, expected: int) -> None:
    if correspondence.row_version != expected:
        raise HTTPException(status_code=409, detail="Version du courrier obsolète")


def _check_status(correspondence: Correspondence, *expected: IncomingStatus) -> None:
    if correspondence.status not in expected:
        raise HTTPException(
            status_code=409,
            detail=f"Transition impossible depuis l’état {correspondence.status.value}",
        )


async def _incoming_command_actor(
    session: AsyncSession,
    user: UserContext,
    correspondence: Correspondence,
    denied_action: str,
    *,
    allow_routing: bool = False,
) -> User:
    actor = await _actor(session, user)
    if (
        allow_routing
        and RoleCode.ROUTING_AUTHORITY in user.roles
        and has_clearance(user, correspondence.confidentiality)
    ):
        return actor
    if await _can_handle_incoming(session, user, actor, correspondence):
        return actor
    await audit(session, actor.id, denied_action, "correspondence", str(correspondence.id))
    await session.commit()
    raise HTTPException(status_code=403, detail="Intervention sur ce courrier non autorisée")


async def _transition(
    session: AsyncSession,
    correspondence: Correspondence,
    actor: User,
    new_status: IncomingStatus,
    action: str,
    *,
    destination: str | None = None,
) -> None:
    previous = correspondence.status.value
    correspondence.status = new_status
    correspondence.row_version += 1
    record_event(
        session,
        correspondence,
        actor,
        action,
        previous_status=previous,
        new_status=new_status.value,
        destination=destination,
    )
    await audit(session, actor.id, action, "correspondence", str(correspondence.id))


@app.post(
    "/api/v1/correspondences/{correspondence_id}/submit-routing",
    response_model=IncomingResponse,
    tags=["workflow"],
)
async def submit_routing(
    correspondence_id: uuid.UUID,
    payload: TransitionCommand,
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE)),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    await _ensure_routing_clearance(session, user, correspondence)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.REGISTERED)
    details = await session.scalar(
        select(IncomingDetails).where(IncomingDetails.correspondence_id == correspondence.id)
    )
    if not details or not details.scan_archived_at or not details.scan_document_id:
        raise HTTPException(
            status_code=409,
            detail="Le scan du courrier doit être déposé et archivé avant la ventilation",
        )
    actor = await _actor(session, user)
    routing_units = {
        recipient.organizational_unit_id
        for recipient in await users_for_roles(session, {RoleCode.ROUTING_AUTHORITY})
    }
    routing_unit = (
        await session.get(OrganizationalUnit, next(iter(routing_units)))
        if len(routing_units) == 1
        else None
    )
    await _transition(
        session, correspondence, actor, IncomingStatus.PENDING_ROUTING, "SUBMITTED_FOR_ROUTING",
        destination=unit_label(routing_unit) if routing_unit else "Autorité de ventilation",
    )
    return await _commit_incoming(session, correspondence)


def _eligible_assignee(unit_id: uuid.UUID, level: ConfidentialityLevel) -> ColumnElement[bool]:
    treatment_role = (
        select(UserRoleScope.id)
        .join(Role, Role.id == UserRoleScope.role_id)
        .where(
            UserRoleScope.user_id == User.id,
            UserRoleScope.organizational_unit_id == unit_id,
            Role.code.in_(TREATMENT_ROLES),
        )
        .correlate(User)
        .exists()
    )
    conditions = [
        User.is_active,
        User.keycloak_enabled,
        User.organizational_unit_id == unit_id,
        treatment_role,
    ]
    if roles := qualifying_clearance_roles(level):
        conditions.append(
            select(UserRoleScope.id)
            .join(Role, Role.id == UserRoleScope.role_id)
            .where(
                UserRoleScope.user_id == User.id,
                UserRoleScope.organizational_unit_id == unit_id,
                Role.code.in_(roles),
            )
            .correlate(User)
            .exists()
        )
    return and_(*conditions)


CandidateLookup = Callable[[str], Awaitable[KeycloakCandidateCheck]]


async def _keycloak_candidate_lookup(request: Request) -> CandidateLookup:
    async def lookup(subject: str) -> KeycloakCandidateCheck:
        return await check_keycloak_candidate(
            settings,
            subject,
            getattr(request.state, "keycloak_http_client", None),
            getattr(request.state, "keycloak_service_tokens", None),
        )

    return lookup


async def _live_candidate_allowed(
    session: AsyncSession,
    actor: User,
    correspondence_id: uuid.UUID,
    candidate: User,
    level: ConfidentialityLevel,
    lookup: CandidateLookup,
) -> bool:
    try:
        check = await lookup(candidate.oidc_subject)
    except HTTPException:
        await audit(
            session,
            actor.id,
            "KEYCLOAK_CANDIDATE_CHECK_FAILED",
            "correspondence",
            str(correspondence_id),
        )
        await session.commit()
        raise
    if not check.enabled or not {role.value for role in TREATMENT_ROLES}.intersection(
        check.realm_roles
    ):
        return False
    required = qualifying_clearance_roles(level)
    return not required or bool({role.value for role in required}.intersection(check.realm_roles))


@app.get(
    "/api/v1/correspondences/{correspondence_id}/eligible-assignees",
    response_model=list[AssignableUser],
    tags=["workflow"],
)
async def list_eligible_assignees(
    correspondence_id: uuid.UUID,
    unit_id: uuid.UUID,
    user: UserContext = Depends(require_role(RoleCode.ROUTING_AUTHORITY)),
    session: AsyncSession = Depends(get_session),
    lookup: CandidateLookup = Depends(_keycloak_candidate_lookup),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    await _ensure_routing_clearance(session, user, correspondence)
    unit = await session.get(OrganizationalUnit, unit_id)
    if unit is None or not unit.is_active:
        raise HTTPException(status_code=404, detail="Unité introuvable")
    await _ensure_routing_target(session, user, unit, correspondence_id)
    candidates = list(await session.scalars(
        select(User)
        .where(_eligible_assignee(unit_id, correspondence.confidentiality))
        .order_by(User.display_name, User.id)
    ))
    actor = await _actor(session, user)
    result = [
        AssignableUser(
            id=candidate.id,
            display_name=candidate.display_name,
            organizational_unit_id=unit_id,
        )
        for candidate in candidates
        if await _live_candidate_allowed(
            session, actor, correspondence_id, candidate, correspondence.confidentiality, lookup
        )
    ]
    await audit(session, actor.id, "ASSIGNEES_LISTED", "correspondence", str(correspondence_id))
    await session.commit()
    return result


@app.post(
    "/api/v1/correspondences/{correspondence_id}/assign",
    response_model=IncomingResponse,
    tags=["workflow"],
)
async def assign_incoming(
    correspondence_id: uuid.UUID,
    payload: AssignCommand,
    user: UserContext = Depends(require_role(RoleCode.ROUTING_AUTHORITY)),
    session: AsyncSession = Depends(get_session),
    lookup: CandidateLookup = Depends(_keycloak_candidate_lookup),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    await _ensure_routing_clearance(session, user, correspondence)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.PENDING_ROUTING, IncomingStatus.ASSIGNED)
    repair = correspondence.status == IncomingStatus.ASSIGNED
    unit = await session.get(OrganizationalUnit, payload.organizational_unit_id)
    if not unit or not unit.is_active:
        raise HTTPException(status_code=400, detail="Entité responsable introuvable ou inactive")
    await _ensure_routing_target(session, user, unit, correspondence.id)
    if (
        correspondence.confidentiality != ConfidentialityLevel.NORMAL
        and not payload.assigned_user_id
    ):
        actor = await _actor(session, user)
        await audit(
            session, actor.id, "ASSIGNMENT_DENIED", "correspondence", str(correspondence.id)
        )
        await session.commit()
        raise HTTPException(status_code=422, detail="Désignez un agent nominativement")
    actor = await _actor(session, user)
    if payload.assigned_user_id:
        assigned_user = await session.scalar(
            select(User).where(
                User.id == payload.assigned_user_id,
                _eligible_assignee(unit.id, correspondence.confidentiality),
            )
        )
        if assigned_user is None:
            raise HTTPException(
                status_code=400,
                detail="L’utilisateur affecté doit être habilité dans l’entité responsable",
            )
        if not await _live_candidate_allowed(
            session, actor, correspondence.id, assigned_user, correspondence.confidentiality, lookup
        ):
            await audit(
                session, actor.id, "ASSIGNMENT_DENIED", "correspondence", str(correspondence.id)
            )
            await session.commit()
            raise HTTPException(
                status_code=400, detail="Agent destinataire non habilité dans Keycloak"
            )
    active = await session.scalars(
        select(Assignment).where(
            Assignment.correspondence_id == correspondence.id,
            Assignment.kind == AssignmentKind.RESPONSIBLE,
            Assignment.status == AssignmentStatus.ACTIVE,
        )
    )
    previous = list(active)
    if repair:
        if (
            len(previous) != 1
            or previous[0].purpose != AssignmentPurpose.INFORMATION
            or previous[0].organizational_unit_id != correspondence.responsible_unit_id
        ):
            raise HTTPException(status_code=409, detail="Une affectation pour action existe déjà")
        prior_unit = await session.get(OrganizationalUnit, previous[0].organizational_unit_id)
        if prior_unit is None:
            raise HTTPException(status_code=409, detail="Unité responsable introuvable")
        await _ensure_routing_target(session, user, prior_unit, correspondence.id)
        await audit(
            session,
            actor.id,
            "INFORMATION_ASSIGNMENT_REPAIRED",
            "correspondence",
            str(correspondence.id),
            metadata={"previous_assignment_id": str(previous[0].id)},
        )
    now = datetime.now(UTC)
    for assignment in previous:
        assignment.status = AssignmentStatus.ENDED
        assignment.ended_at = now
    await session.flush()
    correspondence.responsible_unit_id = unit.id
    correspondence.due_at = payload.due_at
    session.add(
        Assignment(
            correspondence_id=correspondence.id,
            organizational_unit_id=unit.id,
            assigned_user_id=payload.assigned_user_id,
            kind=AssignmentKind.RESPONSIBLE,
            purpose=AssignmentPurpose(payload.purpose),
            due_at=payload.due_at,
            created_by=actor.id,
        )
    )
    recipients = (
        [payload.assigned_user_id]
        if payload.assigned_user_id
        else [
            recipient.id
            for recipient in await users_for_roles(
                session, {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}, unit.id
            )
        ]
    )
    await _notify_recipients(
        session,
        recipients,
        "REASSIGNMENT" if repair else "ASSIGNMENT",
        "Nouveau courrier affecté",
        f"Le courrier {correspondence.reference} vous a été affecté.",
        correspondence.id,
    )
    await _transition(
        session,
        correspondence,
        actor,
        IncomingStatus.ASSIGNED,
        "ASSIGNED",
        destination=unit_label(unit, assigned_user if payload.assigned_user_id else None),
    )
    return await _commit_incoming(session, correspondence)


@app.post(
    "/api/v1/correspondences/{correspondence_id}/reassign",
    response_model=IncomingResponse,
    tags=["workflow"],
)
async def reassign_incoming(
    correspondence_id: uuid.UUID,
    payload: AssignCommand,
    user: UserContext = Depends(require_role(RoleCode.ROUTING_AUTHORITY)),
    session: AsyncSession = Depends(get_session),
    lookup: CandidateLookup = Depends(_keycloak_candidate_lookup),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    await _ensure_routing_clearance(session, user, correspondence)
    actor = await _actor(session, user)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.ASSIGNED, IncomingStatus.IN_PROGRESS)
    if correspondence.archive_status != "ACTIVE":
        raise HTTPException(status_code=409, detail="Le courrier est archivé")
    assignments = list(
        await session.scalars(
            select(Assignment).where(
                Assignment.correspondence_id == correspondence.id,
                Assignment.kind == AssignmentKind.RESPONSIBLE,
                Assignment.status == AssignmentStatus.ACTIVE,
            )
        )
    )
    if (
        len(assignments) != 1
        or assignments[0].purpose != AssignmentPurpose.ACTION
        or assignments[0].organizational_unit_id != correspondence.responsible_unit_id
    ):
        raise HTTPException(status_code=409, detail="Affectation responsable incohérente")
    previous = assignments[0]
    old_unit = await session.get(OrganizationalUnit, previous.organizational_unit_id)
    new_unit = await session.get(OrganizationalUnit, payload.organizational_unit_id)
    if old_unit is None or new_unit is None or not new_unit.is_active:
        raise HTTPException(status_code=400, detail="Entité responsable introuvable ou inactive")
    await _ensure_routing_target(session, user, old_unit, correspondence.id)
    await _ensure_routing_target(session, user, new_unit, correspondence.id)
    if (
        previous.organizational_unit_id == new_unit.id
        and previous.assigned_user_id == payload.assigned_user_id
    ):
        raise HTTPException(status_code=409, detail="Le destinataire est déjà responsable")
    if (
        correspondence.confidentiality != ConfidentialityLevel.NORMAL
        and not payload.assigned_user_id
    ):
        raise HTTPException(status_code=422, detail="Désignez un agent nominativement")
    new_recipient = None
    if payload.assigned_user_id:
        new_recipient = await session.scalar(
            select(User).where(
                User.id == payload.assigned_user_id,
                _eligible_assignee(new_unit.id, correspondence.confidentiality),
            )
        )
        if new_recipient is None:
            raise HTTPException(
                status_code=400, detail="Agent destinataire non habilité dans l’entité"
            )
        if not await _live_candidate_allowed(
            session, actor, correspondence.id, new_recipient, correspondence.confidentiality, lookup
        ):
            await audit(
                session, actor.id, "REASSIGNMENT_DENIED", "correspondence", str(correspondence.id)
            )
            await session.commit()
            raise HTTPException(
                status_code=400, detail="Agent destinataire non habilité dans Keycloak"
            )
    old_recipients = (
        [previous.assigned_user_id]
        if previous.assigned_user_id
        else [
            recipient.id
            for recipient in await users_for_roles(
                session, {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}, old_unit.id
            )
        ]
    )
    new_recipients = (
        [new_recipient.id]
        if new_recipient
        else [
            recipient.id
            for recipient in await users_for_roles(
                session, {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}, new_unit.id
            )
        ]
    )
    now = datetime.now(UTC)
    previous.status = AssignmentStatus.ENDED
    previous.ended_at = now
    await session.flush()
    due_at = payload.due_at if payload.due_at is not None else correspondence.due_at
    correspondence.responsible_unit_id = new_unit.id
    correspondence.due_at = due_at
    replacement = Assignment(
        correspondence_id=correspondence.id,
        organizational_unit_id=new_unit.id,
        assigned_user_id=payload.assigned_user_id,
        kind=AssignmentKind.RESPONSIBLE,
        purpose=AssignmentPurpose.ACTION,
        due_at=due_at,
        created_by=actor.id,
    )
    session.add(replacement)
    await session.flush()
    await audit(
        session,
        actor.id,
        "REASSIGNMENT_RECORDED",
        "correspondence",
        str(correspondence.id),
        metadata={
            "previous_assignment_id": str(previous.id),
            "new_assignment_id": str(replacement.id),
        },
    )
    await _notify_recipients(
        session,
        [recipient for recipient in old_recipients if recipient not in new_recipients],
        "ASSIGNMENT_ENDED",
        "Affectation terminée",
        "Un courrier précédemment affecté a été réorienté hors de votre bannette.",
    )
    await _notify_recipients(
        session,
        new_recipients,
        "REASSIGNMENT",
        "Courrier réaffecté",
        f"Le courrier {correspondence.reference} vous a été affecté.",
        correspondence.id,
    )
    await _transition(
        session,
        correspondence,
        actor,
        IncomingStatus.ASSIGNED,
        "REASSIGNED",
        destination=unit_label(new_unit, new_recipient),
    )
    return await _commit_incoming(session, correspondence)


@app.post(
    "/api/v1/correspondences/{correspondence_id}/assign-copy",
    status_code=status.HTTP_201_CREATED,
    tags=["workflow"],
)
async def assign_copy(
    correspondence_id: uuid.UUID,
    payload: CopyAssignmentCommand,
    user: UserContext = Depends(require_role(RoleCode.ROUTING_AUTHORITY)),
    session: AsyncSession = Depends(get_session),
    lookup: CandidateLookup = Depends(_keycloak_candidate_lookup),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    await _ensure_routing_clearance(session, user, correspondence)
    if payload.expected_row_version is not None:
        _check_version(correspondence, payload.expected_row_version)
    _check_status(
        correspondence,
        IncomingStatus.PENDING_ROUTING,
        IncomingStatus.ASSIGNED,
        IncomingStatus.IN_PROGRESS,
    )
    unit = await session.get(OrganizationalUnit, payload.organizational_unit_id)
    if not unit or not unit.is_active:
        raise HTTPException(status_code=400, detail="Entité destinataire introuvable ou inactive")
    await _ensure_routing_target(session, user, unit, correspondence.id)
    if (
        correspondence.confidentiality != ConfidentialityLevel.NORMAL
        and not payload.assigned_user_id
    ):
        actor = await _actor(session, user)
        await audit(
            session, actor.id, "COPY_ASSIGNMENT_DENIED", "correspondence", str(correspondence.id)
        )
        await session.commit()
        raise HTTPException(status_code=422, detail="Désignez un agent nominativement")
    actor = await _actor(session, user)
    if payload.assigned_user_id:
        assigned_user = await session.scalar(
            select(User).where(
                User.id == payload.assigned_user_id,
                _eligible_assignee(unit.id, correspondence.confidentiality),
            )
        )
        if assigned_user is None:
            raise HTTPException(
                status_code=400,
                detail="L’utilisateur destinataire doit être habilité dans l’entité destinataire",
            )
        if not await _live_candidate_allowed(
            session, actor, correspondence.id, assigned_user, correspondence.confidentiality, lookup
        ):
            await audit(
                session,
                actor.id,
                "COPY_ASSIGNMENT_DENIED",
                "correspondence",
                str(correspondence.id),
            )
            await session.commit()
            raise HTTPException(
                status_code=400, detail="Agent destinataire non habilité dans Keycloak"
            )
    duplicate = await session.scalar(
        select(Assignment.id).where(
            Assignment.correspondence_id == correspondence.id,
            Assignment.kind == AssignmentKind.COPY,
            Assignment.status == AssignmentStatus.ACTIVE,
            Assignment.organizational_unit_id == unit.id,
            Assignment.assigned_user_id == payload.assigned_user_id,
            Assignment.purpose == AssignmentPurpose(payload.purpose),
        )
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="Copie déjà transmise à ce destinataire")
    assignment = Assignment(
        correspondence_id=correspondence.id,
        organizational_unit_id=unit.id,
        assigned_user_id=payload.assigned_user_id,
        kind=AssignmentKind.COPY,
        purpose=AssignmentPurpose(payload.purpose),
        due_at=payload.due_at,
        created_by=actor.id,
    )
    session.add(assignment)
    recipients = (
        [payload.assigned_user_id]
        if payload.assigned_user_id
        else [
            recipient.id
            for recipient in await users_for_roles(
                session, {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}, unit.id
            )
        ]
    )
    await _notify_recipients(
        session,
        recipients,
        "REASSIGNMENT",
        "Copie de courrier reçue",
        f"Une copie du courrier {correspondence.reference} vous a été transmise.",
        correspondence.id,
    )
    record_event(
        session,
        correspondence,
        actor,
        "COPY_ASSIGNED",
        destination=unit_label(unit, assigned_user if payload.assigned_user_id else None),
    )
    await audit(session, actor.id, "COPY_ASSIGNED", "correspondence", str(correspondence.id))
    await session.commit()
    return {"assignment_id": assignment.id, "status": assignment.status}


@app.post(
    "/api/v1/correspondences/{correspondence_id}/start",
    response_model=IncomingResponse,
    tags=["workflow"],
)
async def start_incoming(
    correspondence_id: uuid.UUID,
    payload: TransitionCommand,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    actor = await _incoming_command_actor(session, user, correspondence, "START_DENIED")
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.ASSIGNED)
    unit = await session.get(OrganizationalUnit, correspondence.responsible_unit_id)
    await _transition(
        session,
        correspondence,
        actor,
        IncomingStatus.IN_PROGRESS,
        "STARTED",
        destination=unit_label(unit) if unit else None,
    )
    return await _commit_incoming(session, correspondence)


@app.post(
    "/api/v1/correspondences/{correspondence_id}/instructions",
    status_code=status.HTTP_201_CREATED,
    tags=["workflow"],
)
async def add_instruction(
    correspondence_id: uuid.UUID,
    payload: InstructionCreate,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    actor = await _incoming_command_actor(
        session, user, correspondence, "INSTRUCTION_DENIED", allow_routing=True
    )
    if payload.assignment_id:
        assignment = await session.get(Assignment, payload.assignment_id)
        if not assignment or assignment.correspondence_id != correspondence.id:
            raise HTTPException(status_code=400, detail="Affectation introuvable pour ce courrier")
    instruction = Instruction(
        correspondence_id=correspondence.id,
        assignment_id=payload.assignment_id,
        text=payload.text,
        due_at=payload.due_at,
        created_by=actor.id,
    )
    session.add(instruction)
    record_event(
        session,
        correspondence,
        actor,
        "INSTRUCTION_ADDED",
        destination=await assignment_label(session, assignment) if payload.assignment_id else None,
    )
    await audit(session, actor.id, "INSTRUCTION_ADDED", "correspondence", str(correspondence.id))
    await session.commit()
    return {"instruction_id": instruction.id, "due_at": instruction.due_at}


@app.post(
    "/api/v1/correspondences/{correspondence_id}/request-contribution",
    response_model=IncomingResponse,
    tags=["workflow"],
)
async def request_contribution(
    correspondence_id: uuid.UUID,
    payload: ContributionCreate,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    actor = await _incoming_command_actor(
        session, user, correspondence, "CONTRIBUTION_REQUEST_DENIED"
    )
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.IN_PROGRESS)
    if correspondence.confidentiality != ConfidentialityLevel.NORMAL:
        raise HTTPException(
            status_code=409,
            detail="La contribution nominative des courriers sensibles n’est pas encore disponible",
        )
    target = await session.get(OrganizationalUnit, payload.target_unit_id)
    if not target or not target.is_active:
        raise HTTPException(status_code=400, detail="Entité contributrice introuvable ou inactive")
    session.add(
        ContributionRequest(
            correspondence_id=correspondence.id,
            target_unit_id=target.id,
            request_text=payload.request_text,
            due_at=payload.due_at,
            created_by=actor.id,
        )
    )
    session.add(
        Assignment(
            correspondence_id=correspondence.id,
            organizational_unit_id=target.id,
            kind=AssignmentKind.CONTRIBUTION,
            due_at=payload.due_at,
            created_by=actor.id,
        )
    )
    recipients = [
        recipient.id
        for recipient in await users_for_roles(
            session, {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}, target.id
        )
    ]
    await _notify_recipients(
        session,
        recipients,
        "CONTRIBUTION_REQUEST",
        "Contribution demandée",
        f"Une contribution est demandée pour le courrier {correspondence.reference}.",
        correspondence.id,
    )
    await _transition(
        session,
        correspondence,
        actor,
        IncomingStatus.PENDING_CONTRIBUTION,
        "CONTRIBUTION_REQUESTED",
        destination=unit_label(target),
    )
    return await _commit_incoming(session, correspondence)


async def _open_contribution_for_user(
    session: AsyncSession,
    user: UserContext,
    actor: User,
    correspondence_id: uuid.UUID,
    *,
    lock: bool = False,
) -> tuple[ContributionRequest, Assignment, Correspondence]:
    if TREATMENT_ROLES.intersection(user.roles) and user.unit_ids:
        query = (
            select(ContributionRequest, Assignment, Correspondence)
            .join(Correspondence, Correspondence.id == ContributionRequest.correspondence_id)
            .join(
                Assignment,
                and_(
                    Assignment.correspondence_id == Correspondence.id,
                    Assignment.organizational_unit_id == ContributionRequest.target_unit_id,
                ),
            )
            .where(
                *_visible_task_filters(user, actor),
                Correspondence.id == correspondence_id,
                Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
                Correspondence.status == IncomingStatus.PENDING_CONTRIBUTION,
                ContributionRequest.status == ContributionStatus.REQUESTED,
                Assignment.kind == AssignmentKind.CONTRIBUTION,
            )
            .order_by(
                ContributionRequest.created_at.desc(),
                ContributionRequest.id,
                Assignment.assigned_at.desc(),
                Assignment.id,
            )
            .limit(1)
        )
        if lock:
            query = query.with_for_update(of=Correspondence)
        row = (await session.execute(query)).first()
        if row is not None:
            contribution, assignment, correspondence = row
            return contribution, assignment, correspondence

    action = "CONTRIBUTION_COMPLETE_DENIED" if lock else "CONTRIBUTION_READ_DENIED"
    await audit(session, actor.id, action, "correspondence", str(correspondence_id))
    await session.commit()
    raise HTTPException(status_code=403, detail="Demande de contribution inaccessible")


@app.get(
    "/api/v1/correspondences/{correspondence_id}/contribution",
    response_model=ContributionDetail,
    tags=["workflow"],
)
async def get_contribution(
    correspondence_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ContributionDetail:
    actor = await _actor(session, user)
    contribution, _, correspondence = await _open_contribution_for_user(
        session, user, actor, correspondence_id
    )
    result = ContributionDetail(
        reference=correspondence.reference,
        subject=correspondence.subject,
        request_text=contribution.request_text,
        due_at=contribution.due_at,
        row_version=correspondence.row_version,
    )
    await audit(session, actor.id, "CONTRIBUTION_READ", "correspondence", str(correspondence_id))
    await session.commit()
    return result


@app.get(
    "/api/v1/correspondences/{correspondence_id}/contribution-responses",
    response_model=list[ContributionResponse],
    tags=["workflow"],
)
async def list_contribution_responses(
    correspondence_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[ContributionResponse]:
    actor = await _actor(session, user)
    authorized = select(Correspondence.id).where(
        Correspondence.id == correspondence_id,
        Correspondence.type == CorrespondenceType.INCOMING,
        Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
        _responsible_assignment(user, actor, include_completed=True),
    )
    if not TREATMENT_ROLES.intersection(user.roles) or await session.scalar(authorized) is None:
        await audit(
            session,
            actor.id,
            "CONTRIBUTION_RESPONSES_DENIED",
            "correspondence",
            str(correspondence_id),
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Réponses aux contributions inaccessibles")

    # Reapply the scope when fetching content in case the responsible unit changed.
    query = (
        select(ContributionRequest, OrganizationalUnit.name)
        .join(OrganizationalUnit, OrganizationalUnit.id == ContributionRequest.target_unit_id)
        .where(
            ContributionRequest.correspondence_id == authorized.scalar_subquery(),
            ContributionRequest.status == ContributionStatus.COMPLETED,
            ContributionRequest.response_text.is_not(None),
        )
        .order_by(ContributionRequest.completed_at.desc().nulls_last(), ContributionRequest.id)
        .offset(offset)
        .limit(limit)
    )
    result = [
        ContributionResponse(
            id=contribution.id,
            unit_name=unit_name,
            response_text=contribution.response_text,
            completed_at=contribution.completed_at,
        )
        for contribution, unit_name in (await session.execute(query)).all()
    ]
    await audit(
        session, actor.id, "CONTRIBUTION_RESPONSES_READ", "correspondence", str(correspondence_id)
    )
    await session.commit()
    return result


@app.post(
    "/api/v1/correspondences/{correspondence_id}/complete-contribution",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["workflow"],
)
async def complete_contribution(
    correspondence_id: uuid.UUID,
    payload: ContributionComplete,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    actor = await _actor(session, user)
    contribution, assignment, correspondence = await _open_contribution_for_user(
        session, user, actor, correspondence_id, lock=True
    )
    _check_version(correspondence, payload.expected_row_version)
    completed_at = datetime.now(UTC)
    contribution.status = ContributionStatus.COMPLETED
    contribution.response_text = payload.response_text
    contribution.completed_at = completed_at
    assignment.status = AssignmentStatus.COMPLETED
    assignment.ended_at = completed_at
    unit = await session.get(OrganizationalUnit, correspondence.responsible_unit_id)
    await _transition(
        session,
        correspondence,
        actor,
        IncomingStatus.IN_PROGRESS,
        "CONTRIBUTION_COMPLETED",
        destination=unit_label(unit) if unit else None,
    )
    await _notify_recipients(
        session,
        await responsible_recipients(session, correspondence),
        "CONTRIBUTION_COMPLETED",
        "Contribution reçue",
        f"Une contribution au courrier {correspondence.reference} a été transmise.",
        correspondence.id,
    )
    await session.commit()


@app.post(
    "/api/v1/correspondences/{correspondence_id}/prepare-reply",
    response_model=IncomingResponse,
    tags=["workflow"],
)
async def prepare_reply(
    correspondence_id: uuid.UUID,
    payload: TransitionCommand,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    actor = await _incoming_command_actor(session, user, correspondence, "PREPARE_REPLY_DENIED")
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.IN_PROGRESS)
    await _transition(
        session, correspondence, actor, IncomingStatus.PENDING_REPLY, "REPLY_PREPARED"
    )
    return await _commit_incoming(session, correspondence)


@app.post(
    "/api/v1/correspondences/{correspondence_id}/attach-reply",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["workflow"],
)
async def attach_reply(
    correspondence_id: uuid.UUID,
    payload: ReplyNumberCommand,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    correspondence = await _locked_incoming(session, correspondence_id)
    actor = await _actor(session, user)
    if not await _has_responsibility(session, user, actor, correspondence):
        await audit(
            session, actor.id, "ATTACH_REPLY_DENIED", "correspondence", str(correspondence.id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Rattachement non autorisé")
    _check_status(correspondence, IncomingStatus.PENDING_REPLY)
    outgoing = await session.scalar(
        _registered_replies(user, actor).where(
            OutgoingDetails.official_number == payload.official_number.strip().upper(),
        )
    )
    if outgoing is None:
        await audit(
            session, actor.id, "ATTACH_REPLY_DENIED", "correspondence", str(correspondence.id)
        )
        await session.commit()
        raise HTTPException(status_code=404, detail="Réponse enregistrée introuvable")
    outgoing_case = await session.get(Correspondence, outgoing.correspondence_id)
    if outgoing_case is None or LEVELS.index(outgoing_case.confidentiality) < LEVELS.index(
        correspondence.confidentiality
    ):
        await audit(
            session, actor.id, "ATTACH_REPLY_DENIED", "correspondence", str(correspondence.id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Niveau de réponse insuffisant")
    existing = await session.scalar(
        select(CorrespondenceLink.id).where(
            CorrespondenceLink.source_id == outgoing.correspondence_id,
            CorrespondenceLink.target_id == correspondence.id,
            CorrespondenceLink.relation == "REPLY_TO",
        )
    )
    if existing is not None:
        return
    # Répéter un rattachement existant est sans effet. Tout nouveau lien est interdit
    # après transmission de la réponse pour approbation.
    if await _reply_handed_off(session, correspondence.id):
        await audit(
            session, actor.id, "ATTACH_REPLY_DENIED", "correspondence", str(correspondence.id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Rattachement non autorisé")
    _check_version(correspondence, payload.expected_row_version)
    session.add(
        CorrespondenceLink(
            source_id=outgoing.correspondence_id,
            target_id=correspondence.id,
            relation="REPLY_TO",
            created_by=actor.id,
        )
    )
    await _transition(session, correspondence, actor, IncomingStatus.PENDING_REPLY, "REPLY_LINKED")
    await session.commit()


@app.post(
    "/api/v1/correspondences/{correspondence_id}/close-with-reply",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["workflow"],
)
async def close_with_reply(
    correspondence_id: uuid.UUID,
    payload: ReplyNumberCommand,
    user: UserContext = Depends(
        require_role(RoleCode.MAIL_OFFICE, detail="Habilitation de clôture insuffisante")
    ),
    session: AsyncSession = Depends(get_session),
) -> None:
    correspondence = await _locked_incoming(session, correspondence_id)
    actor = await _actor(session, user)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.PENDING_REPLY)
    link_id = await session.scalar(
        closing_replies(correspondence.id, actor.id, LEVELS[: clearance_rank(user) + 1])
        .with_only_columns(CorrespondenceLink.id)
        .where(OutgoingDetails.official_number == payload.official_number.strip().upper())
    )
    if link_id is None:
        await audit(
            session, actor.id, "CLOSE_WITH_REPLY_DENIED", "correspondence", str(correspondence.id)
        )
        await session.commit()
        raise HTTPException(status_code=409, detail="Réponse indisponible pour la clôture")
    correspondence.closed_at = datetime.now(UTC)
    await _transition(
        session, correspondence, actor, IncomingStatus.CLOSED_WITH_REPLY, "CLOSED_WITH_REPLY"
    )
    await audit(session, actor.id, "CLOSING_REPLY_USED", "correspondence_link", str(link_id))
    await session.commit()


@app.post(
    "/api/v1/correspondences/{correspondence_id}/close-without-reply",
    response_model=IncomingResponse,
    tags=["workflow"],
)
async def close_without_reply(
    correspondence_id: uuid.UUID,
    payload: CloseWithoutReplyCommand,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    actor = await _incoming_command_actor(
        session, user, correspondence, "CLOSE_WITHOUT_REPLY_DENIED", allow_routing=True
    )
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.IN_PROGRESS)
    if not correspondence.responsible_unit_id:
        raise HTTPException(status_code=409, detail="Aucune entité responsable")
    correspondence.closed_at = datetime.now(UTC)
    correspondence.closure_reason = payload.reason
    await _transition(
        session,
        correspondence,
        actor,
        IncomingStatus.CLOSED_WITHOUT_REPLY,
        "CLOSED_WITHOUT_REPLY",
    )
    await audit(
        session, actor.id, "CLOSURE_REASON_RECORDED", "correspondence", str(correspondence.id)
    )
    return await _commit_incoming(session, correspondence)


async def _outgoing_response(
    session: AsyncSession, correspondence: Correspondence
) -> OutgoingResponse:
    details = await session.scalar(
        select(OutgoingDetails).where(OutgoingDetails.correspondence_id == correspondence.id)
    )
    version = await session.scalar(
        select(DocumentVersion)
        .where(DocumentVersion.correspondence_id == correspondence.id)
        .order_by(DocumentVersion.version_number.desc())
        .limit(1)
    )
    if not details or not version:
        raise HTTPException(status_code=500, detail="Courrier départ incohérent")
    return OutgoingResponse(
        content_text=version.content_text,
        archive_status=correspondence.archive_status,
        confidentiality=correspondence.confidentiality,
        id=correspondence.id,
        created_by=correspondence.created_by,
        type=correspondence.type,
        reference=correspondence.reference,
        official_number=details.official_number,
        subject=correspondence.subject,
        summary=correspondence.summary,
        status=correspondence.status,
        origin=details.origin,
        row_version=correspondence.row_version,
        current_version_id=version.id,
        current_document_id=version.document_id,
        current_version_number=version.version_number,
        current_version_locked=version.is_locked,
    )


async def _locked_outgoing(session: AsyncSession, correspondence_id: uuid.UUID) -> Correspondence:
    filters = (
        Correspondence.id == correspondence_id,
        Correspondence.type == CorrespondenceType.OUTGOING,
    )
    if session.get_bind().dialect.name == "sqlite":
        # SQLite ignore FOR UPDATE. Une écriture neutre prend le verrou avant la lecture,
        # sans modifier la date métier ni le numéro de version.
        statement = (
            update(Correspondence)
            .where(*filters)
            .values(updated_at=Correspondence.updated_at)
            .returning(Correspondence)
        )
    else:
        statement = select(Correspondence).where(*filters).with_for_update()
    correspondence = await session.scalar(statement.execution_options(populate_existing=True))
    if not correspondence:
        raise HTTPException(status_code=404, detail="Courrier départ introuvable")
    return correspondence


async def _outgoing_version(session: AsyncSession, correspondence_id: uuid.UUID) -> DocumentVersion:
    version = await session.scalar(
        select(DocumentVersion)
        .where(DocumentVersion.correspondence_id == correspondence_id)
        .order_by(DocumentVersion.version_number.desc())
        .limit(1)
    )
    if not version:
        raise HTTPException(status_code=409, detail="Aucune version documentaire")
    return version


async def _commit_outgoing(
    session: AsyncSession, correspondence: Correspondence
) -> OutgoingResponse:
    # Capturer la version écrite tant que le verrou protège encore le dossier.
    await session.flush()
    response = await _outgoing_response(session, correspondence)
    await session.commit()
    return response


@app.post(
    "/api/v1/outgoing",
    response_model=OutgoingResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["outgoing"],
)
async def create_outgoing(
    payload: OutgoingCreate,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    if not _can_draft(user):
        await audit(session, actor.id, "OUTGOING_CREATE_DENIED", "correspondence")
        await session.commit()
        raise HTTPException(status_code=403, detail="Habilitation de création insuffisante")
    reply_ids = sorted(set(payload.reply_to_ids))
    if (payload.origin == OutgoingOrigin.REPLY) != bool(reply_ids):
        raise HTTPException(
            status_code=422, detail="Une réponse doit être liée à un courrier arrivé"
        )
    reply_targets = []
    for incoming_id in reply_ids:
        incoming = await session.scalar(
            select(Correspondence)
            .where(
                Correspondence.id == incoming_id, Correspondence.type == CorrespondenceType.INCOMING
            )
            .with_for_update()
        )
        if incoming is None or not await _can_handle_incoming(session, user, actor, incoming):
            await audit(
                session, actor.id, "OUTGOING_REPLY_DENIED", "correspondence", str(incoming_id)
            )
            await session.commit()
            raise HTTPException(status_code=403, detail="Création d’une réponse non autorisée")
        _check_status(incoming, *REPLY_CREATION_STATES)
        reply_targets.append(incoming)
    reply_level = max(
        (incoming.confidentiality for incoming in reply_targets),
        key=LEVELS.index,
        default=ConfidentialityLevel.NORMAL,
    )
    reference = f"DEP-PROJET-{uuid.uuid4().hex[:12].upper()}"
    correspondence = Correspondence(
        type=CorrespondenceType.OUTGOING,
        reference=reference,
        subject=payload.subject,
        summary=payload.summary,
        confidentiality=reply_level,
        letter_date=payload.letter_date,
        status=IncomingStatus.DRAFT,
        responsible_unit_id=actor.organizational_unit_id,
        created_by=actor.id,
    )
    session.add(correspondence)
    await session.flush()
    session.add(OutgoingDetails(correspondence_id=correspondence.id, origin=payload.origin))
    for contact_payload, role in [
        *[(recipient, "RECIPIENT") for recipient in payload.recipients],
        *[(copy, "CC") for copy in payload.copies],
    ]:
        contact = Contact(**contact_payload.model_dump())
        session.add(contact)
        await session.flush()
        session.add(
            CorrespondenceParty(
                correspondence_id=correspondence.id, contact_id=contact.id, role=role
            )
        )
    for incoming in reply_targets:
        session.add(
            CorrespondenceLink(
                source_id=correspondence.id,
                target_id=incoming.id,
                relation="REPLY_TO",
                created_by=actor.id,
            )
        )
        if incoming.status == IncomingStatus.IN_PROGRESS:
            await _transition(
                session, incoming, actor, IncomingStatus.PENDING_REPLY, "REPLY_PREPARED"
            )
    version = DocumentVersion(
        correspondence_id=correspondence.id,
        version_number=1,
        kind=DocumentVersionKind.DRAFT,
        content_text=payload.draft_text,
        mime_type="text/plain",
        created_by=actor.id,
    )
    session.add(version)
    record_event(session, correspondence, actor, "OUTGOING_CREATED", new_status="DRAFT")
    await audit(session, actor.id, "OUTGOING_CREATED", "correspondence", str(correspondence.id))
    return await _commit_outgoing(session, correspondence)


async def _document_correspondence(
    session: AsyncSession, document_id: uuid.UUID
) -> tuple[Document, Correspondence]:
    result = (
        await session.execute(
            select(Document, Correspondence)
            .join(Correspondence, Correspondence.id == Document.correspondence_id)
            .where(Document.id == document_id)
        )
    ).first()
    if not result:
        raise HTTPException(status_code=404, detail="Document introuvable")
    return result


async def _ensure_document_access(
    session: AsyncSession, user: UserContext, correspondence: Correspondence, *, write: bool = False
) -> User:
    actor = await _actor(session, user)
    if (
        write
        and correspondence.type == CorrespondenceType.INCOMING
        and not INCOMING_GLOBAL_ROLES.intersection(user.roles)
    ):
        allowed = await _can_handle_incoming(session, user, actor, correspondence)
    elif (
        write
        and correspondence.type == CorrespondenceType.OUTGOING
        and correspondence.created_by == actor.id
        and correspondence.status not in (IncomingStatus.DRAFT, IncomingStatus.RETURNED)
        and not OUTGOING_GLOBAL_ROLES.intersection(user.roles)
    ):
        allowed = False
    else:
        allowed = await _can_read_correspondence(session, user, actor, correspondence.id)
    allowed = allowed and has_clearance(user, correspondence.confidentiality)
    if not allowed:
        await audit(
            session, actor.id, "DOCUMENT_ACCESS_DENIED", "correspondence", str(correspondence.id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Accès au document refusé")
    return actor


async def _store_uploaded_document(
    session: AsyncSession,
    correspondence: Correspondence,
    actor: User,
    file: UploadFile,
    storage,
) -> Document:
    settings = get_settings()
    content = await file.read(settings.max_upload_bytes + 1)
    filename = file.filename or "document"
    mime_type = file.content_type or "application/octet-stream"
    try:
        validate_file(filename, mime_type, content, settings.max_upload_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    document_id = uuid.uuid4()
    clean, scan_error = ClamAVScanner(settings).scan(content)
    storage_key = document_key(correspondence.id, document_id, filename)
    if not clean:
        storage_key = f"quarantine/{storage_key}"
    try:
        storage.put(storage_key, content, mime_type)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Stockage documentaire indisponible") from exc
    document = Document(
        id=document_id,
        correspondence_id=correspondence.id,
        original_filename=filename,
        mime_type=mime_type,
        size_bytes=len(content),
        sha256=sha256(content),
        storage_key=storage_key,
        security_status=(
            DocumentSecurityStatus.CLEAN if clean else DocumentSecurityStatus.QUARANTINED
        ),
        ocr_status=(
            OcrStatus.QUEUED if clean and mime_type in OCR_MIME_TYPES else OcrStatus.NOT_REQUESTED
        ),
        failure_reason=scan_error,
        created_by=actor.id,
        quarantined_at=None if clean else datetime.now(UTC),
    )
    session.add(document)
    await audit(session, actor.id, "DOCUMENT_UPLOADED", "document", str(document.id))
    return document


def _publish_document_ocr(document_id: str) -> None:
    try:
        from app.worker import process_document_ocr

        process_document_ocr.apply_async(args=[document_id], retry=False, ignore_result=True)
    except Exception:
        # QUEUED a déjà été validé en base. Beat reprendra la publication.
        logging.getLogger(__name__).warning("Publication OCR différée")


def _queue_document_ocr(tasks: BackgroundTasks, document: Document) -> None:
    if document.ocr_status == OcrStatus.QUEUED and get_settings().celery_enabled:
        tasks.add_task(_publish_document_ocr, str(document.id))


@app.get(
    "/api/v1/correspondences/{correspondence_id}/documents",
    response_model=list[DocumentListItem],
    tags=["documents"],
)
async def list_correspondence_documents(
    correspondence_id: uuid.UUID,
    response: Response,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    exclude_id: uuid.UUID | None = None,
):
    correspondence = await session.get(Correspondence, correspondence_id)
    if correspondence is None:
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    actor = await _ensure_document_access(session, user, correspondence)
    query = select(Document).where(Document.correspondence_id == correspondence_id)
    if exclude_id is not None:
        query = query.where(Document.id != exclude_id)
    documents = await session.scalars(
        query.order_by(Document.created_at.desc(), Document.id.desc()).offset(offset).limit(limit)
    )
    result = [DocumentListItem.model_validate(document) for document in documents]
    await audit(session, actor.id, "DOCUMENT_LIST_READ", "correspondence", str(correspondence_id))
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return result


@app.post(
    "/api/v1/correspondences/{correspondence_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["documents"],
)
async def upload_document(
    correspondence_id: uuid.UUID,
    tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    correspondence = await session.get(Correspondence, correspondence_id)
    if not correspondence:
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    actor = await _ensure_document_access(session, user, correspondence, write=True)
    document = await _store_uploaded_document(session, correspondence, actor, file, storage)
    await session.commit()
    await session.refresh(document)
    _queue_document_ocr(tasks, document)
    return document


@app.post(
    "/api/v1/correspondences/{correspondence_id}/attachments",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["documents"],
)
async def upload_attachment(
    correspondence_id: uuid.UUID,
    tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    correspondence = await session.scalar(
        select(Correspondence)
        .where(Correspondence.id == correspondence_id)
        .with_for_update()
    )
    if correspondence is None:
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    actor = await _ensure_document_access(session, user, correspondence, write=True)
    if correspondence.type == CorrespondenceType.INCOMING:
        permitted = RoleCode.MAIL_OFFICE in user.roles or await _can_handle_incoming(
            session, user, actor, correspondence
        )
        valid_states = (
            IncomingStatus.REGISTERED,
            IncomingStatus.PENDING_ROUTING,
            IncomingStatus.ASSIGNED,
            IncomingStatus.IN_PROGRESS,
            IncomingStatus.PENDING_CONTRIBUTION,
            IncomingStatus.PENDING_REPLY,
        )
    else:
        permitted = correspondence.created_by == actor.id
        valid_states = (IncomingStatus.DRAFT, IncomingStatus.RETURNED)
    if not permitted:
        await audit(
            session, actor.id, "ATTACHMENT_UPLOAD_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Ajout de pièce non autorisé")
    if correspondence.archive_status != "ACTIVE" or correspondence.status not in valid_states:
        await audit(
            session,
            actor.id,
            "ATTACHMENT_UPLOAD_REJECTED",
            "correspondence",
            str(correspondence_id),
        )
        await session.commit()
        raise HTTPException(status_code=409, detail="Le courrier ne permet plus l’ajout de pièces")
    document = await _store_uploaded_document(session, correspondence, actor, file, storage)
    await audit(session, actor.id, "ATTACHMENT_UPLOADED", "document", str(document.id))
    await session.commit()
    await session.refresh(document)
    _queue_document_ocr(tasks, document)
    return document


@app.post(
    "/api/v1/incoming/{correspondence_id}/scan-archive",
    response_model=IncomingResponse,
    tags=["incoming"],
)
async def archive_incoming_scan(
    correspondence_id: uuid.UUID,
    payload: IncomingScanArchiveCommand,
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE)),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    document = await session.get(Document, payload.document_id)
    if not document or document.correspondence_id != correspondence.id:
        raise HTTPException(status_code=404, detail="Document du courrier introuvable")
    if document.security_status != DocumentSecurityStatus.CLEAN:
        raise HTTPException(
            status_code=409,
            detail="Le document n’est pas validé par l’analyse antivirus",
        )
    actor = await _actor(session, user)
    details = await session.scalar(
        select(IncomingDetails).where(IncomingDetails.correspondence_id == correspondence.id)
    )
    if not details:
        raise HTTPException(status_code=500, detail="Détails du courrier arrivé absents")
    now = datetime.now(UTC)
    details.scan_document_id = document.id
    details.scanned_at = now
    details.scan_archived_at = now
    record_event(session, correspondence, actor, "INCOMING_SCAN_ARCHIVED")
    await audit(
        session,
        actor.id,
        "INCOMING_SCAN_ARCHIVED",
        "correspondence",
        str(correspondence.id),
    )
    return await _commit_incoming(session, correspondence)


@app.get(
    "/api/v1/documents/{document_id}/status",
    response_model=DocumentStatusResponse,
    tags=["documents"],
)
async def read_document_status(
    document_id: uuid.UUID,
    response: Response,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    document, correspondence = await _document_correspondence(session, document_id)
    actor = await _ensure_document_access(session, user, correspondence)
    await audit(session, actor.id, "DOCUMENT_STATUS_READ", "document", str(document.id))
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return document


@app.post(
    "/api/v1/documents/{document_id}/retry-ocr",
    response_model=DocumentResponse,
    tags=["documents"],
)
async def retry_ocr(
    document_id: uuid.UUID,
    tasks: BackgroundTasks,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    document, correspondence = await _document_correspondence(session, document_id)
    actor = await _ensure_document_access(session, user, correspondence, write=True)
    # Sérialiser les relances concurrentes après le contrôle des droits.
    await session.refresh(document, with_for_update=True)
    if document.security_status != DocumentSecurityStatus.CLEAN:
        raise HTTPException(status_code=423, detail="Document non disponible")
    if document.mime_type not in OCR_MIME_TYPES:
        raise HTTPException(status_code=415, detail="Format non pris en charge par l’OCR")
    if document.ocr_status == OcrStatus.QUEUED:
        return document
    if document.ocr_status != OcrStatus.FAILED:
        raise HTTPException(status_code=409, detail="Seul un OCR en échec peut être relancé")
    document.ocr_status = OcrStatus.QUEUED
    document.ocr_attempts = 0
    document.ocr_lease_until = None
    document.failure_reason = None
    await audit(session, actor.id, "DOCUMENT_OCR_RETRIED", "document", str(document.id))
    await session.commit()
    _queue_document_ocr(tasks, document)
    return document


@app.get("/api/v1/documents/{document_id}/download", tags=["documents"])
async def download_document(
    document_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    document, correspondence = await _document_correspondence(session, document_id)
    actor = await _ensure_document_access(session, user, correspondence)
    if document.security_status != DocumentSecurityStatus.CLEAN:
        raise HTTPException(status_code=423, detail="Document en quarantaine ou non validé")
    url = storage.presigned_get_url(document.storage_key, get_settings().storage_presign_seconds)
    await audit(session, actor.id, "DOCUMENT_DOWNLOADED", "document", str(document.id))
    await session.commit()
    return {"url": url, "expires_in": get_settings().storage_presign_seconds}


@app.get("/api/v1/documents/{document_id}/content", tags=["documents"])
async def read_document_content(
    document_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    document, correspondence = await _document_correspondence(session, document_id)
    actor = await _ensure_document_access(session, user, correspondence)
    if document.security_status != DocumentSecurityStatus.CLEAN:
        await audit(session, actor.id, "DOCUMENT_READ_BLOCKED", "document", str(document.id))
        await session.commit()
        raise HTTPException(status_code=423, detail="Document en quarantaine ou non validé")
    try:
        content = storage.get(document.storage_key)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Document indisponible") from exc
    await audit(session, actor.id, "DOCUMENT_READ", "document", str(document.id))
    await session.commit()
    return Response(
        content=content,
        media_type=document.mime_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@app.get("/api/v1/search", response_model=list[SearchResult], tags=["search"])
async def search_correspondences(
    filters: Annotated[SearchFilters, Query()],
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    if not (OUTGOING_GLOBAL_ROLES.intersection(user.roles) or _can_treat(user)):
        await audit(session, actor.id, "SEARCH_DENIED", "correspondence")
        await session.commit()
        raise HTTPException(status_code=403, detail="Habilitation de recherche insuffisante")
    result = await search(session, filters, _readable_correspondence(user, actor))
    await audit(session, actor.id, "SEARCH_EXECUTED", "correspondence")
    await session.commit()
    return result


@app.get(
    "/api/v1/correspondences/{correspondence_id}/keywords",
    response_model=list[str],
    tags=["search"],
)
async def get_correspondence_keywords(
    correspondence_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    readable = await _can_read_correspondence(session, user, actor, correspondence_id)
    if not readable and RoleCode.ARCHIVE_READER in user.roles:
        readable = (
            await session.scalar(
                _readable_archives(user)
                .with_only_columns(ArchiveRecord.correspondence_id, maintain_column_froms=True)
                .where(ArchiveRecord.correspondence_id == correspondence_id)
            )
            is not None
        )
    if not readable:
        await audit(
            session, actor.id, "KEYWORDS_READ_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    labels = await list_keywords(session, correspondence_id)
    await audit(session, actor.id, "KEYWORDS_READ", "correspondence", str(correspondence_id))
    await session.commit()
    return labels


@app.put(
    "/api/v1/correspondences/{correspondence_id}/keywords",
    response_model=list[str],
    tags=["search"],
)
async def set_correspondence_keywords(
    correspondence_id: uuid.UUID,
    payload: KeywordUpdate,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    correspondence = await session.scalar(
        select(Correspondence).where(Correspondence.id == correspondence_id).with_for_update()
    )
    if not correspondence:
        await audit(
            session, actor.id, "KEYWORDS_UPDATE_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    editable = has_clearance(user, correspondence.confidentiality) and (
        RoleCode.MAIL_OFFICE in user.roles
        or (
            correspondence.type == CorrespondenceType.OUTGOING
            and correspondence.created_by == actor.id
            and correspondence.status in {IncomingStatus.DRAFT, IncomingStatus.RETURNED}
            and _can_draft(user)
        )
    )
    if not editable:
        await audit(
            session, actor.id, "KEYWORDS_UPDATE_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Modification des mots-clés non autorisée")
    if correspondence.row_version != payload.expected_row_version:
        await audit(
            session, actor.id, "KEYWORDS_UPDATE_CONFLICT", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=409, detail="Version du courrier obsolète")
    try:
        labels, changed = await replace_keywords(session, correspondence_id, payload.keywords)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if changed:
        correspondence.row_version += 1
        record_event(session, correspondence, actor, "KEYWORDS_UPDATED")
        await audit(session, actor.id, "KEYWORDS_UPDATED", "correspondence", str(correspondence_id))
    await session.commit()
    return labels


def _link_read_scope(user: UserContext, actor: User) -> ColumnElement[bool]:
    scope = _readable_correspondence(user, actor)
    if RoleCode.ARCHIVE_READER in user.roles:
        archived_ids = _readable_archives(user).with_only_columns(
            ArchiveRecord.correspondence_id, maintain_column_froms=True
        )
        scope = or_(scope, Correspondence.id.in_(archived_ids))
    return scope


@app.get(
    "/api/v1/correspondences/{correspondence_id}/links",
    response_model=list[RelatedCorrespondence],
    tags=["correspondences"],
)
async def get_correspondence_links(
    correspondence_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    scope = _link_read_scope(user, actor)
    if (
        await session.scalar(
            select(Correspondence.id).where(Correspondence.id == correspondence_id, scope)
        )
        is None
    ):
        await audit(
            session, actor.id, "LINKS_READ_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    links = list(
        await session.scalars(
            select(CorrespondenceLink)
            .where(
                or_(
                    CorrespondenceLink.source_id == correspondence_id,
                    CorrespondenceLink.target_id == correspondence_id,
                )
            )
            .order_by(CorrespondenceLink.created_at, CorrespondenceLink.id)
        )
    )
    linked_ids = {
        link.target_id if link.source_id == correspondence_id else link.source_id for link in links
    }
    visible = {
        item.id: item
        for item in await session.scalars(
            select(Correspondence).where(Correspondence.id.in_(linked_ids), scope)
        )
    }
    result = [
        RelatedCorrespondence(
            correspondence_id=other.id,
            reference=other.reference,
            subject=other.subject,
            correspondence_type=other.type,
            relation=link.relation,
            direction=(
                "source_to_target" if link.source_id == correspondence_id else "target_to_source"
            ),
            archived=other.archive_status == "ARCHIVED",
        )
        for link in links
        if (
            other := visible.get(
                link.target_id if link.source_id == correspondence_id else link.source_id
            )
        )
        is not None
    ]
    await audit(session, actor.id, "LINKS_READ", "correspondence", str(correspondence_id))
    await session.commit()
    return result


@app.post(
    "/api/v1/correspondences/{correspondence_id}/links",
    response_model=RelatedCorrespondence,
    status_code=201,
    tags=["correspondences"],
)
async def create_correspondence_link(
    correspondence_id: uuid.UUID,
    payload: RelationCreate,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    source = await session.scalar(
        select(Correspondence).where(Correspondence.id == correspondence_id).with_for_update()
    )
    if source is None:
        await audit(
            session, actor.id, "LINK_CREATE_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    editable = has_clearance(user, source.confidentiality) and (
        RoleCode.MAIL_OFFICE in user.roles
        or (
            source.type == CorrespondenceType.OUTGOING
            and source.created_by == actor.id
            and source.status in {IncomingStatus.DRAFT, IncomingStatus.RETURNED}
            and _can_draft(user)
        )
    )
    if not editable:
        await audit(
            session, actor.id, "LINK_CREATE_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Ajout de lien non autorisé")
    if source.row_version != payload.expected_row_version:
        await audit(
            session, actor.id, "LINK_CREATE_CONFLICT", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=409, detail="Version du courrier obsolète")
    target = await session.scalar(
        select(Correspondence).where(
            Correspondence.reference == payload.target_reference,
            _link_read_scope(user, actor),
        )
    )
    if target is None:
        await audit(
            session, actor.id, "LINK_CREATE_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=404, detail="Courrier lié introuvable")
    if target.id == source.id:
        raise HTTPException(status_code=422, detail="Un courrier ne peut pas être lié à lui-même")
    exists = await session.scalar(
        select(CorrespondenceLink.id).where(
            CorrespondenceLink.relation == payload.relation,
            or_(
                and_(
                    CorrespondenceLink.source_id == source.id,
                    CorrespondenceLink.target_id == target.id,
                ),
                and_(
                    payload.relation == "RELATED_TO",
                    CorrespondenceLink.source_id == target.id,
                    CorrespondenceLink.target_id == source.id,
                ),
            ),
        )
    )
    if exists is not None:
        raise HTTPException(status_code=409, detail="Ce lien existe déjà")
    session.add(
        CorrespondenceLink(
            source_id=source.id, target_id=target.id, relation=payload.relation, created_by=actor.id
        )
    )
    source.row_version += 1
    record_event(session, source, actor, "CORRESPONDENCE_LINKED")
    await audit(session, actor.id, "CORRESPONDENCE_LINKED", "correspondence", str(source.id))
    await session.commit()
    return RelatedCorrespondence(
        correspondence_id=target.id,
        reference=target.reference,
        subject=target.subject,
        correspondence_type=target.type,
        relation=payload.relation,
        direction="source_to_target",
        archived=target.archive_status == "ARCHIVED",
    )


@app.post(
    "/api/v1/correspondences/{correspondence_id}/archive",
    response_model=ArchiveResponse,
    tags=["archive"],
)
async def archive_correspondence(
    correspondence_id: uuid.UUID,
    payload: ArchiveCommand,
    user: UserContext = Depends(
        require_role(RoleCode.MAIL_OFFICE, detail="Habilitation d’archivage insuffisante")
    ),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    correspondence = await session.scalar(
        select(Correspondence).where(Correspondence.id == correspondence_id).with_for_update()
    )
    if not correspondence:
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    if correspondence.status not in {
        IncomingStatus.CLOSED,
        IncomingStatus.CLOSED_WITHOUT_REPLY,
        IncomingStatus.CLOSED_WITH_REPLY,
    }:
        raise HTTPException(status_code=409, detail="Le courrier doit être clôturé avant archivage")
    if correspondence.archive_status == "ARCHIVED":
        raise HTTPException(status_code=409, detail="Courrier déjà archivé")
    record = await session.scalar(
        select(ArchiveRecord)
        .where(ArchiveRecord.correspondence_id == correspondence_id)
        .with_for_update()
    )
    if (record is not None) != (correspondence.archive_status == "REOPENED") or (
        record and not record.reopened_at
    ):
        raise HTTPException(status_code=409, detail="État de l’archive incohérent")
    final_document_id = payload.final_document_id
    metadata = {}
    if record and record.final_document_id:
        if final_document_id and final_document_id != record.final_document_id:
            raise HTTPException(status_code=409, detail="Le document définitif est conservé")
        final_document_id = record.final_document_id
    if final_document_id is None and correspondence.type == CorrespondenceType.INCOMING:
        details = await session.scalar(
            select(IncomingDetails).where(IncomingDetails.correspondence_id == correspondence_id)
        )
        if details and (details.scan_document_id or details.scan_archived_at):
            if not details.scan_archived_at or not details.scan_document_id:
                raise HTTPException(status_code=409, detail="Scan d’origine incomplet")
            final_document_id = details.scan_document_id
        elif not payload.missing_document_reason:
            raise HTTPException(status_code=409, detail="Justifiez l’absence de pièce définitive")
        else:
            metadata["missing_document_reason"] = payload.missing_document_reason
    if final_document_id is None and correspondence.type == CorrespondenceType.OUTGOING:
        final_document_id = await session.scalar(
            select(DocumentVersion.document_id)
            .where(
                DocumentVersion.correspondence_id == correspondence.id,
                DocumentVersion.kind == DocumentVersionKind.SIGNED,
                DocumentVersion.is_locked.is_(True),
            )
            .order_by(DocumentVersion.version_number.desc())
            .limit(1)
        )
    if final_document_id:
        document = await session.get(Document, final_document_id)
        if not document or document.correspondence_id != correspondence.id:
            raise HTTPException(status_code=400, detail="Document final invalide")
        if document.security_status != DocumentSecurityStatus.CLEAN:
            raise HTTPException(status_code=409, detail="Document final non validé")
        if correspondence.type == CorrespondenceType.OUTGOING:
            locked_version = await session.scalar(
                select(DocumentVersion.id).where(
                    DocumentVersion.document_id == document.id,
                    DocumentVersion.is_locked.is_(True),
                )
            )
            if locked_version is None:
                raise HTTPException(
                    status_code=409,
                    detail="Le document final doit être lié à une version signée verrouillée",
                )
        if correspondence.type == CorrespondenceType.INCOMING:
            try:
                content = await run_in_threadpool(storage.get, document.storage_key)
            except Exception as exc:
                raise HTTPException(status_code=503, detail="Scan inaccessible") from exc
            if len(content) != document.size_bytes or sha256(content) != document.sha256:
                raise HTTPException(status_code=409, detail="Intégrité du scan non confirmée")
    actor = await _actor(session, user)
    correspondence.archive_status = "ARCHIVED"
    if record:
        metadata.update(
            {
                "previous_archived_at": record.archived_at.isoformat(),
                "previous_created_by": str(record.created_by),
                "previous_retention_rule": record.retention_rule,
                "previous_physical_location": record.physical_location,
                "previous_final_document_id": str(record.final_document_id)
                if record.final_document_id
                else None,
                "reopened_at": record.reopened_at.isoformat(),
                "reopened_reason": record.reopened_reason,
            }
        )
        record.archived_at = datetime.now(UTC)
        record.reopened_at = None
        record.reopened_reason = None
    else:
        record = ArchiveRecord(correspondence_id=correspondence.id)
        session.add(record)
    record.created_by = actor.id
    record.final_document_id = final_document_id
    record.retention_rule = payload.retention_rule
    if payload.physical_location is not None:
        record.physical_location = payload.physical_location
    record_event(session, correspondence, actor, "CORRESPONDENCE_ARCHIVED")
    await audit(
        session,
        actor.id,
        "CORRESPONDENCE_ARCHIVED",
        "correspondence",
        str(correspondence.id),
        metadata=metadata,
    )
    await session.commit()
    await session.refresh(record)
    return record


def _readable_archives(user: UserContext):
    query = select(ArchiveRecord, Correspondence).join(Correspondence).where(clearance_scope(user))
    if INCOMING_GLOBAL_ROLES.intersection(user.roles):
        return query
    if not ARCHIVE_ROLES.intersection(user.roles):
        raise HTTPException(status_code=403, detail="Habilitation d’archives insuffisante")
    return query.where(
        Correspondence.responsible_unit_id.in_(user.unit_ids),
    )


@app.get("/api/v1/archive", response_model=list[ArchiveListItem], tags=["archive"])
async def list_archive(
    q: str | None = Query(default=None, min_length=2, max_length=200),
    mode: Literal["all", "metadata", "documents"] = Query(default="all"),
    reference: str | None = Query(default=None, min_length=1, max_length=200),
    keyword: str | None = Query(default=None, min_length=1, max_length=100),
    correspondence_type: CorrespondenceType | None = Query(default=None),
    unit_id: uuid.UUID | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(
        require_role(*ARCHIVE_ROLES, detail="Habilitation d’archives insuffisante")
    ),
    session: AsyncSession = Depends(get_session),
):
    if mode == "documents" and not q:
        raise HTTPException(status_code=422, detail="Indiquez un terme documentaire")
    query = _readable_archives(user)
    if reference:
        query = query.where(Correspondence.reference.icontains(reference, autoescape=True))
    if keyword:
        query = query.where(keyword_match(keyword, exact=True))
    if correspondence_type:
        query = query.where(Correspondence.type == correspondence_type)
    if unit_id:
        query = query.where(Correspondence.responsible_unit_id == unit_id)
    if q:
        matches = []
        if mode != "documents":
            matches.extend(
                (
                    Correspondence.reference.icontains(q, autoescape=True),
                    Correspondence.subject.icontains(q, autoescape=True),
                    Correspondence.summary.icontains(q, autoescape=True),
                    keyword_match(q),
                )
            )
        if mode != "metadata" and (term := normalize_text(q)):
            hits = matching_documents(term, session.get_bind().dialect.name == "postgresql")
            matches.append(Correspondence.id.in_(select(hits.c.correspondence_id)))
        query = query.where(or_(*matches) if matches else Correspondence.id.is_(None))
    rows = await session.execute(
        query.order_by(ArchiveRecord.archived_at.desc(), ArchiveRecord.id.desc())
        .offset(offset)
        .limit(limit)
    )
    items = {
        record.correspondence_id: ArchiveListItem(
            **ArchiveResponse.model_validate(record).model_dump(),
            reference=correspondence.reference,
            subject=correspondence.subject,
            summary=correspondence.summary,
            status=correspondence.status,
            final_document_id=record.final_document_id,
            can_add_final_scan=(
                RoleCode.MAIL_OFFICE in user.roles
                and correspondence.type == CorrespondenceType.INCOMING
                and correspondence.archive_status == "ARCHIVED"
                and record.final_document_id is None
            ),
        )
        for record, correspondence in rows
    }
    if items:
        visible = (
            _readable_archives(user)
            .with_only_columns(ArchiveRecord.correspondence_id, maintain_column_froms=True)
            .subquery()
        )
        links = await session.scalars(
            select(CorrespondenceLink)
            .where(
                or_(
                    CorrespondenceLink.source_id.in_(items),
                    CorrespondenceLink.target_id.in_(items),
                ),
                CorrespondenceLink.source_id.in_(select(visible.c.correspondence_id)),
                CorrespondenceLink.target_id.in_(select(visible.c.correspondence_id)),
                CorrespondenceLink.relation.in_(
                    ("REPLY_TO", "FOLLOW_UP_TO", "REMINDER_OF", "RELATED_TO")
                ),
            )
            .order_by(CorrespondenceLink.created_at, CorrespondenceLink.id)
        )
        visible_links = list(links)
        linked_ids = {
            identifier for link in visible_links for identifier in (link.source_id, link.target_id)
        }
        references = dict(
            (
                await session.execute(
                    select(Correspondence.id, Correspondence.reference).where(
                        Correspondence.id.in_(linked_ids)
                    )
                )
            ).all()
        )
        for link in visible_links:
            if link.target_id in items:
                items[link.target_id].links.append(
                    ArchivedLink(
                        correspondence_id=link.source_id,
                        reference=references[link.source_id],
                        label={
                            "REPLY_TO": "Réponse",
                            "FOLLOW_UP_TO": "Suivi",
                            "REMINDER_OF": "Relance",
                            "RELATED_TO": "Courrier associé",
                        }[link.relation],
                    )
                )
            if link.source_id in items:
                items[link.source_id].links.append(
                    ArchivedLink(
                        correspondence_id=link.target_id,
                        reference=references[link.target_id],
                        label={
                            "REPLY_TO": "Courrier initial",
                            "FOLLOW_UP_TO": "Courrier suivi",
                            "REMINDER_OF": "Courrier relancé",
                            "RELATED_TO": "Courrier associé",
                        }[link.relation],
                    )
                )
    actor = await _actor(session, user)
    await audit(session, actor.id, "ARCHIVE_LISTED", "archive")
    await session.commit()
    return list(items.values())


@app.post(
    "/api/v1/archive/{correspondence_id}/document",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["archive"],
)
async def add_archived_scan(
    correspondence_id: uuid.UUID,
    tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE)),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
) -> None:
    correspondence = await _locked_incoming(session, correspondence_id)
    record = await session.scalar(
        select(ArchiveRecord)
        .where(ArchiveRecord.correspondence_id == correspondence.id)
        .with_for_update()
    )
    if not record or correspondence.archive_status != "ARCHIVED":
        raise HTTPException(status_code=409, detail="Le courrier entrant doit être archivé")
    if record.final_document_id is not None:
        raise HTTPException(status_code=409, detail="Un document final est déjà conservé")
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Sélectionnez un PDF")
    actor = await _actor(session, user)
    document = await _store_uploaded_document(session, correspondence, actor, file, storage)
    if document.security_status != DocumentSecurityStatus.CLEAN:
        await session.commit()
        raise HTTPException(status_code=423, detail="Le scan est en quarantaine")
    await session.flush()
    record.final_document_id = document.id
    record_event(session, correspondence, actor, "ARCHIVE_SCAN_ADDED")
    await audit(session, actor.id, "ARCHIVE_SCAN_ADDED", "document", str(document.id))
    await session.commit()
    _queue_document_ocr(tasks, document)


@app.get("/api/v1/archive/{correspondence_id}/document", tags=["archive"])
async def download_archived_document(
    correspondence_id: uuid.UUID,
    user: UserContext = Depends(
        require_role(*ARCHIVE_ROLES, detail="Habilitation d’archives insuffisante")
    ),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    record = await session.scalar(
        _readable_archives(user).where(ArchiveRecord.correspondence_id == correspondence_id)
    )
    actor = await _actor(session, user)
    document = (
        await session.get(Document, record.final_document_id)
        if record and record.final_document_id
        else None
    )
    if not document or document.correspondence_id != correspondence_id:
        # Même trace et même réponse pour une absence et un dossier hors périmètre.
        await audit(
            session,
            actor.id,
            "ARCHIVE_DOCUMENT_UNAVAILABLE",
            "correspondence",
            str(correspondence_id),
        )
        await session.commit()
        raise HTTPException(status_code=404, detail="Document final indisponible")
    if document.security_status != DocumentSecurityStatus.CLEAN:
        await audit(session, actor.id, "ARCHIVE_DOCUMENT_BLOCKED", "document", str(document.id))
        await session.commit()
        raise HTTPException(status_code=423, detail="Document final non validé")
    try:
        content = storage.get(document.storage_key)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Document final inaccessible") from exc
    await audit(session, actor.id, "ARCHIVE_DOCUMENT_READ", "document", str(document.id))
    await session.commit()
    return Response(
        content=content,
        media_type=document.mime_type,
        headers={"Content-Disposition": "attachment", "Cache-Control": "private, no-store"},
    )


@app.post(
    "/api/v1/correspondences/{correspondence_id}/archive/reopen",
    response_model=ArchiveResponse,
    tags=["archive"],
)
async def reopen_archive(
    correspondence_id: uuid.UUID,
    payload: ReopenCommand,
    user: UserContext = Depends(
        require_role(
            RoleCode.FUNCTIONAL_ADMIN,
            RoleCode.AUDITOR,
            detail="Autorisation exceptionnelle requise",
        )
    ),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await session.scalar(
        select(Correspondence).where(Correspondence.id == correspondence_id).with_for_update()
    )
    record = await session.scalar(
        select(ArchiveRecord)
        .where(ArchiveRecord.correspondence_id == correspondence_id)
        .with_for_update()
    )
    if not record or not correspondence:
        raise HTTPException(status_code=404, detail="Archive introuvable")
    if correspondence.archive_status != "ARCHIVED" or record.reopened_at:
        raise HTTPException(status_code=409, detail="L’archive n’est pas fermée")
    actor = await _actor(session, user)
    record.reopened_at = datetime.now(UTC)
    record.reopened_reason = payload.reason
    correspondence.archive_status = "REOPENED"
    record_event(session, correspondence, actor, "ARCHIVE_REOPENED")
    await audit(session, actor.id, "ARCHIVE_REOPENED", "correspondence", str(correspondence.id))
    await session.commit()
    await session.refresh(record)
    return record


@app.get("/api/v1/outgoing", response_model=list[OutgoingResponse], tags=["outgoing"])
async def list_outgoing(
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    signature_only: bool = Query(default=False),
    correspondence_id: uuid.UUID | None = Query(default=None),
    etat: IncomingStatus | None = None,
    origin: OutgoingOrigin | None = None,
):
    actor = await _actor(session, user)
    if signature_only and RoleCode.SIGNATORY not in user.roles:
        await audit(session, actor.id, "SIGNATURE_QUEUE_DENIED", "correspondence")
        await session.commit()
        raise HTTPException(status_code=403, detail="Habilitation de signature insuffisante")
    if not (OUTGOING_GLOBAL_ROLES.intersection(user.roles) or _can_treat(user)):
        await audit(session, actor.id, "OUTGOING_LIST_DENIED", "correspondence")
        await session.commit()
        raise HTTPException(status_code=403, detail="Habilitation courrier sortant insuffisante")
    query = select(Correspondence).where(Correspondence.type == CorrespondenceType.OUTGOING)
    if signature_only:
        query = query.where(
            Correspondence.status == IncomingStatus.PENDING_SIGNATURE,
            clearance_scope(user),
        )
    else:
        query = query.where(
            _outgoing_scope(user, actor, include_tasks=correspondence_id is not None)
        )
    if correspondence_id is not None:
        query = query.where(Correspondence.id == correspondence_id)
    elif not signature_only:
        if etat is not None:
            query = query.where(Correspondence.status == etat)
        if origin is not None:
            query = query.where(
                select(OutgoingDetails.correspondence_id)
                .where(
                    OutgoingDetails.correspondence_id == Correspondence.id,
                    OutgoingDetails.origin == origin,
                )
                .exists()
            )
    rows = await session.scalars(
        query.order_by(Correspondence.created_at.desc(), Correspondence.id.desc())
        .offset(offset)
        .limit(limit)
    )
    result = [await _outgoing_response(session, row) for row in rows]
    if correspondence_id is not None and not result and not signature_only:
        await audit(
            session, actor.id, "OUTGOING_READ_DENIED", "correspondence", str(correspondence_id)
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Accès au courrier sortant refusé")
    if signature_only:
        await audit(session, actor.id, "SIGNATURE_QUEUE_LISTED", "correspondence")
    else:
        await audit(session, actor.id, "OUTGOING_LISTED", "correspondence")
    await session.commit()
    return result


async def _outgoing_writer(
    session: AsyncSession,
    user: UserContext,
    correspondence: Correspondence,
    denied_action: str,
) -> User:
    actor = await _actor(session, user)
    if (
        _can_draft(user)
        and correspondence.created_by == actor.id
        and has_clearance(user, correspondence.confidentiality)
    ):
        return actor
    await audit(session, actor.id, denied_action, "correspondence", str(correspondence.id))
    await session.commit()
    raise HTTPException(status_code=403, detail="Rédaction de ce courrier non autorisée")


@app.post(
    "/api/v1/outgoing/{correspondence_id}/submit",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def submit_outgoing(
    correspondence_id: uuid.UUID,
    payload: OutgoingTransition,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_outgoing(session, correspondence_id)
    actor = await _outgoing_writer(session, user, correspondence, "OUTGOING_SUBMIT_DENIED")
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.DRAFT, IncomingStatus.RETURNED)
    version = await _outgoing_version(session, correspondence.id)
    if version.kind != DocumentVersionKind.DRAFT or not version.content_text:
        raise HTTPException(status_code=409, detail="Une version brouillon non vide est requise")
    approvers = [recipient.id for recipient in await users_for_roles(session, {RoleCode.APPROVER})]
    await _notify_recipients(
        session,
        approvers,
        "APPROVAL_REQUEST",
        "Validation demandée",
        f"Le courrier {correspondence.reference} attend votre validation.",
        correspondence.id,
    )
    await _transition(
        session, correspondence, actor, IncomingStatus.PENDING_APPROVAL, "SUBMITTED_FOR_APPROVAL"
    )
    return await _commit_outgoing(session, correspondence)


@app.post(
    "/api/v1/outgoing/{correspondence_id}/versions",
    response_model=OutgoingResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["outgoing"],
)
async def create_outgoing_version(
    correspondence_id: uuid.UUID,
    payload: OutgoingVersionCreate,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_outgoing(session, correspondence_id)
    actor = await _outgoing_writer(session, user, correspondence, "OUTGOING_VERSION_DENIED")
    previous = await _outgoing_version(session, correspondence.id)
    if previous.is_locked or previous.kind == DocumentVersionKind.SIGNED:
        await audit(
            session,
            actor.id,
            "LOCKED_VERSION_CHANGE_DENIED",
            "correspondence",
            str(correspondence.id),
            metadata={"version_id": str(previous.id), "reason": "LOCKED_VERSION"},
        )
        await session.commit()
        raise HTTPException(status_code=409, detail="La version courante est verrouillée")
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.DRAFT, IncomingStatus.RETURNED)
    version = DocumentVersion(
        correspondence_id=correspondence.id,
        version_number=previous.version_number + 1,
        kind=DocumentVersionKind.DRAFT,
        content_text=payload.content_text,
        mime_type="text/plain",
        created_by=actor.id,
    )
    session.add(version)
    await _transition(
        session, correspondence, actor, correspondence.status, "OUTGOING_VERSION_CREATED"
    )
    return await _commit_outgoing(session, correspondence)


async def _approve_or_reject(
    correspondence_id: uuid.UUID,
    payload: OutgoingTransition,
    user: UserContext,
    session: AsyncSession,
    approved: bool,
) -> OutgoingResponse:
    correspondence = await _locked_outgoing(session, correspondence_id)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.PENDING_APPROVAL)
    actor = await _actor(session, user)
    version = await _outgoing_version(session, correspondence.id)
    session.add(
        Approval(
            correspondence_id=correspondence.id,
            document_version_id=version.id,
            actor_user_id=actor.id,
            status=ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED,
            comment=payload.comment,
        )
    )
    await _transition(
        session,
        correspondence,
        actor,
        IncomingStatus.APPROVED if approved else IncomingStatus.RETURNED,
        "APPROVED" if approved else "RETURNED_FOR_CORRECTION",
    )
    if not approved and correspondence.created_by:
        await _notify_recipients(
            session,
            [correspondence.created_by],
            "RETURNED_FOR_CORRECTION",
            "Courrier retourné pour correction",
            f"Le courrier {correspondence.reference} doit être corrigé.",
            correspondence.id,
        )
    return await _commit_outgoing(session, correspondence)


@app.post(
    "/api/v1/outgoing/{correspondence_id}/approve",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def approve_outgoing(
    correspondence_id: uuid.UUID,
    payload: OutgoingTransition,
    user: UserContext = Depends(require_role(RoleCode.APPROVER)),
    session: AsyncSession = Depends(get_session),
):
    return await _approve_or_reject(correspondence_id, payload, user, session, True)


@app.post(
    "/api/v1/outgoing/{correspondence_id}/reject",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def reject_outgoing(
    correspondence_id: uuid.UUID,
    payload: OutgoingTransition,
    user: UserContext = Depends(require_role(RoleCode.APPROVER)),
    session: AsyncSession = Depends(get_session),
):
    if not payload.comment:
        raise HTTPException(status_code=422, detail="Un motif de retour est requis")
    return await _approve_or_reject(correspondence_id, payload, user, session, False)


@app.post(
    "/api/v1/outgoing/{correspondence_id}/request-signature",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def request_signature(
    correspondence_id: uuid.UUID,
    payload: TransitionCommand,
    user: UserContext = Depends(require_role(RoleCode.APPROVER)),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_outgoing(session, correspondence_id)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.APPROVED)
    actor = await _actor(session, user)
    signatories = [
        recipient.id for recipient in await users_for_roles(session, {RoleCode.SIGNATORY})
    ]
    await _notify_recipients(
        session,
        signatories,
        "SIGNATURE_REQUEST",
        "Signature demandée",
        f"Le courrier {correspondence.reference} attend votre signature.",
        correspondence.id,
    )
    await _transition(
        session, correspondence, actor, IncomingStatus.PENDING_SIGNATURE, "SIGNATURE_REQUESTED"
    )
    return await _commit_outgoing(session, correspondence)


@app.post(
    "/api/v1/outgoing/{correspondence_id}/sign",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def sign_outgoing(
    correspondence_id: uuid.UUID,
    payload: SignOutgoing,
    user: UserContext = Depends(require_role(RoleCode.SIGNATORY)),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_outgoing(session, correspondence_id)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.PENDING_SIGNATURE)
    actor = await _actor(session, user)
    previous = await _outgoing_version(session, correspondence.id)
    document = await session.get(Document, payload.document_id)
    if (
        not document
        or document.correspondence_id != correspondence.id
        or document.security_status != DocumentSecurityStatus.CLEAN
        or document.mime_type != "application/pdf"
    ):
        raise HTTPException(status_code=409, detail="Déposez le PDF signé de ce courrier")
    signed = DocumentVersion(
        document_id=document.id,
        correspondence_id=correspondence.id,
        version_number=previous.version_number + 1,
        kind=DocumentVersionKind.SIGNED,
        content_text=previous.content_text,
        storage_key=document.storage_key,
        mime_type=document.mime_type,
        is_locked=True,
        scanned_at=datetime.now(UTC),
        archived_at=datetime.now(UTC),
        created_by=actor.id,
    )
    session.add(signed)
    await session.flush()
    session.add(
        Signature(
            correspondence_id=correspondence.id,
            document_version_id=signed.id,
            signer_user_id=actor.id,
            mode=SignatureMode.MANUSCRIPT_DEPOSIT,
            signed_document_reference=document.storage_key,
        )
    )
    await _transition(
        session, correspondence, actor, IncomingStatus.SIGNED, "SIGNED_MANUSCRIPT_DEPOSITED"
    )
    return await _commit_outgoing(session, correspondence)


MAX_SEQUENCE_VALUE = 2_147_483_647  # Type INTEGER de numbering_sequences.last_value.


async def _highest_official_number(session: AsyncSession, stem: str) -> int:
    # Les anciens suffixes ARR hexadécimaux ont 12 caractères, même s’ils ne
    # contiennent que des chiffres. Seuls les numéros décimaux du compteur comptent.
    pattern = rf"^{stem}[0-9]{{6,10}}$"
    suffixes = union_all(
        *(
            select(cast(func.substr(column, len(stem) + 1), BigInteger).label("number")).where(
                column.regexp_match(pattern)
            )
            for column in (Correspondence.reference, OutgoingDetails.official_number)
        )
    ).subquery()
    highest = await session.scalar(select(func.max(suffixes.c.number)))
    return highest or 0


async def _next_official_number(session: AsyncSession, prefix: str | None = None) -> str:
    prefix = prefix or settings.outgoing_number_prefix
    year = datetime.now(UTC).year
    stem = f"{prefix}-{year}-"
    insert = sqlite_insert if session.get_bind().dialect.name == "sqlite" else postgres_insert
    # L’UPSERT sérialise aussi deux premières allocations pour le même exercice.
    # Le verrou du compteur reste acquis jusqu’au commit du courrier et de l’audit.
    allocation = (
        insert(NumberingSequence)
        .values(prefix=prefix, year=year, last_value=1)
        .on_conflict_do_update(
            index_elements=[NumberingSequence.prefix, NumberingSequence.year],
            set_={"last_value": NumberingSequence.last_value + 1},
            where=NumberingSequence.last_value < MAX_SEQUENCE_VALUE,
        )
        .returning(NumberingSequence.last_value)
    )
    value = await session.scalar(allocation)
    if value is None:
        raise HTTPException(status_code=409, detail="Séquence annuelle épuisée")

    # Deux recherches sur index uniques suffisent hors initialisation et import.
    candidate = f"{stem}{value:06d}"
    occupied = or_(
        select(Correspondence.id).where(Correspondence.reference == candidate).exists(),
        select(OutgoingDetails.correspondence_id)
        .where(OutgoingDetails.official_number == candidate)
        .exists(),
    )
    if value <= 1 or await session.scalar(select(occupied)):
        highest = await _highest_official_number(session, stem)
        if highest >= MAX_SEQUENCE_VALUE:
            raise HTTPException(status_code=409, detail="Séquence annuelle épuisée")
        if highest >= value:
            value = highest + 1
            await session.execute(
                update(NumberingSequence)
                .where(NumberingSequence.prefix == prefix, NumberingSequence.year == year)
                .values(last_value=value)
            )
    return f"{stem}{value:06d}"


@app.post(
    "/api/v1/outgoing/{correspondence_id}/register",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def register_outgoing(
    correspondence_id: uuid.UUID,
    payload: TransitionCommand,
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE)),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    correspondence = await _locked_outgoing(session, correspondence_id)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.SIGNED)
    actor = await _actor(session, user)
    details = await session.scalar(
        select(OutgoingDetails).where(OutgoingDetails.correspondence_id == correspondence.id)
    )
    if not details:
        raise HTTPException(status_code=500, detail="Détails du courrier départ absents")
    if details.official_number is not None:
        raise HTTPException(status_code=409, detail="Ce courrier possède déjà un numéro officiel")
    version = await session.scalar(
        select(DocumentVersion)
        .where(DocumentVersion.correspondence_id == correspondence.id)
        .order_by(DocumentVersion.version_number.desc())
        .limit(1)
        .with_for_update()
    )
    unavailable = False
    try:
        valid = version is not None and await valid_signed_deposit(
            session, version, storage, settings.max_upload_bytes
        )
    except StorageUnavailable:
        valid = False
        unavailable = True
    if not valid:
        action = "REGISTRATION_STORAGE_UNAVAILABLE" if unavailable else "REGISTRATION_INVALID_SCAN"
        await audit(session, actor.id, action, "correspondence", str(correspondence.id))
        await session.commit()
        if unavailable:
            raise HTTPException(status_code=503, detail="Stockage documentaire indisponible")
        raise HTTPException(status_code=409, detail="Dépôt du PDF signé absent ou invalide")
    details.official_number = await _next_official_number(session)
    correspondence.reference = details.official_number
    recipients = await users_for_roles(session, {RoleCode.MAIL_OFFICE})
    await _notify_recipients(
        session,
        [recipient.id for recipient in recipients],
        "READY_TO_DISPATCH",
        "Courrier à expédier",
        f"Le courrier {correspondence.reference} est prêt à être expédié.",
        correspondence.id,
    )
    await _transition(
        session, correspondence, actor, IncomingStatus.REGISTERED, "REGISTERED_OFFICIALLY"
    )
    return await _commit_outgoing(session, correspondence)


@app.post(
    "/api/v1/outgoing/{correspondence_id}/dispatch",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def dispatch_outgoing(
    correspondence_id: uuid.UUID,
    payload: DispatchOutgoing,
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE)),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_outgoing(session, correspondence_id)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.REGISTERED)
    actor = await _actor(session, user)
    if payload.dispatched_at > datetime.now(UTC):
        raise HTTPException(status_code=422, detail="La date d’expédition ne peut pas être future")
    session.add(
        Dispatch(
            correspondence_id=correspondence.id,
            proof_reference=payload.proof_reference,
            dispatched_at=payload.dispatched_at.astimezone(UTC),
            created_by=actor.id,
        )
    )
    if correspondence.created_by:
        await _notify_recipients(
            session,
            [correspondence.created_by],
            "DISPATCH",
            "Courrier expédié",
            f"Le courrier {correspondence.reference} a été expédié.",
            correspondence.id,
        )
    await _transition(
        session,
        correspondence,
        actor,
        IncomingStatus.DISPATCHED,
        "DISPATCHED",
        destination=await dispatch_label(session, correspondence.id),
    )
    return await _commit_outgoing(session, correspondence)


@app.post(
    "/api/v1/outgoing/{correspondence_id}/close",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def close_outgoing(
    correspondence_id: uuid.UUID,
    payload: TransitionCommand,
    user: UserContext = Depends(require_role(RoleCode.MAIL_OFFICE)),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_outgoing(session, correspondence_id)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.DISPATCHED)
    actor = await _actor(session, user)
    correspondence.closed_at = datetime.now(UTC)
    await _transition(session, correspondence, actor, IncomingStatus.CLOSED, "CLOSED")
    return await _commit_outgoing(session, correspondence)


REPORT_GLOBAL_ROLES = {
    RoleCode.MAIL_OFFICE,
    RoleCode.ROUTING_AUTHORITY,
    RoleCode.FUNCTIONAL_ADMIN,
    RoleCode.AUDITOR,
}


class _ReportRow(NamedTuple):
    correspondence: Correspondence
    dispatched_at: datetime | None
    official_at: datetime | None


def _utc_boundary(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


async def _report_rows(
    session: AsyncSession,
    user: UserContext,
    period_start: datetime | None,
    period_end: datetime | None,
    unit_id: uuid.UUID | None = None,
) -> list[_ReportRow]:
    start, end = _utc_boundary(period_start), _utc_boundary(period_end)
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="La période est inversée")
    conditions = []
    requested_units = [unit_id] if unit_id else user.unit_ids
    if not any(role in REPORT_GLOBAL_ROLES for role in user.roles):
        actor = await _actor(session, user)
        if not _can_treat(user) or any(item not in user.unit_ids for item in requested_units):
            await audit(session, actor.id, "REPORT_ACCESS_DENIED", "report")
            await session.commit()
            raise HTTPException(status_code=403, detail="Périmètre organisationnel insuffisant")
        conditions.append(Correspondence.responsible_unit_id.in_(requested_units))
        conditions.append(_readable_correspondence(user, actor))
    elif unit_id:
        conditions.append(Correspondence.responsible_unit_id == unit_id)
    conditions.append(clearance_scope(user))
    # Agréger avant le filtre de période pour ne jamais compter un réenvoi.
    dispatches = (
        select(
            Dispatch.correspondence_id,
            func.min(Dispatch.dispatched_at).label("dispatched_at"),
        )
        .where(
            Dispatch.dispatched_at <= datetime.now(UTC),
            func.length(func.trim(Dispatch.proof_reference)) > 0,
        )
        .group_by(Dispatch.correspondence_id)
        .subquery()
    )
    registrations = (
        select(
            WorkflowEvent.correspondence_id,
            func.min(WorkflowEvent.created_at).label("official_at"),
        )
        .where(WorkflowEvent.action == "REGISTERED_OFFICIALLY")
        .group_by(WorkflowEvent.correspondence_id)
        .subquery()
    )
    effective_at = func.coalesce(dispatches.c.dispatched_at, Correspondence.registered_at)
    if start:
        conditions.append(effective_at >= start)
    if end:
        conditions.append(effective_at <= end)
    query = (
        select(Correspondence, dispatches.c.dispatched_at, registrations.c.official_at)
        .outerjoin(
            dispatches,
            and_(
                dispatches.c.correspondence_id == Correspondence.id,
                Correspondence.type == CorrespondenceType.OUTGOING,
                Correspondence.status.in_((IncomingStatus.DISPATCHED, IncomingStatus.CLOSED)),
            ),
        )
        .outerjoin(registrations, registrations.c.correspondence_id == Correspondence.id)
        .where(*conditions)
        .order_by(effective_at, Correspondence.id)
    )
    return [_ReportRow(*row) for row in await session.execute(query)]


async def _dashboard_summary(
    session: AsyncSession,
    user: UserContext,
    period_start: datetime | None,
    period_end: datetime | None,
    unit_id: uuid.UUID | None,
) -> DashboardSummary:
    records = await _report_rows(session, user, period_start, period_end, unit_id)
    now = datetime.now(UTC)
    rows = [record.correspondence for record in records]
    received = [row for row in rows if row.type == CorrespondenceType.INCOMING]
    outgoing = [row for row in rows if row.type == CorrespondenceType.OUTGOING]
    closed = [
        row
        for row in received
        if row.closed_at
        and row.closed_at >= row.registered_at
        and row.status
        in (
            IncomingStatus.CLOSED_WITH_REPLY,
            IncomingStatus.CLOSED_WITHOUT_REPLY,
            IncomingStatus.CLOSED,
        )
    ]
    with_due = [row for row in closed if row.due_at]
    on_time = [row for row in with_due if row.closed_at <= row.due_at]
    processing_days = [
        (row.closed_at - row.registered_at).total_seconds() / 86400 for row in closed
    ]
    dispatch_days = [
        (record.dispatched_at - record.official_at).total_seconds() / 86400
        for record in records
        if record.official_at
        and record.dispatched_at
        and record.dispatched_at >= record.official_at
    ]
    by_unit_ids = {row.responsible_unit_id for row in rows if row.responsible_unit_id}
    units = {}
    if by_unit_ids:
        units = dict(
            (
                await session.execute(
                    select(OrganizationalUnit.id, OrganizationalUnit.name).where(
                        OrganizationalUnit.id.in_(by_unit_ids)
                    )
                )
            ).all()
        )
    metrics: dict[uuid.UUID | None, DashboardUnitMetric] = {}
    for row, dispatched_at, _ in records:
        key = row.responsible_unit_id
        if key not in metrics:
            metrics[key] = DashboardUnitMetric(
                unit_id=key,
                unit_name=units.get(key, "Entité inconnue") if key else "Sans entité",
                received=0,
                sent=0,
                open=0,
                overdue=0,
            )
        metric = metrics[key]
        metric.received += int(row.type == CorrespondenceType.INCOMING)
        metric.sent += int(dispatched_at is not None)
        metric.open += int(row.closed_at is None and row.status not in TERMINAL_STATUSES)
        metric.overdue += int(is_overdue(row, now))
    return DashboardSummary(
        period_start=period_start,
        period_end=period_end,
        received=len(received),
        sent=sum(metric.sent for metric in metrics.values()),
        to_route=sum(row.status == IncomingStatus.PENDING_ROUTING for row in received),
        in_progress=sum(
            row.status
            in {
                IncomingStatus.IN_PROGRESS,
                IncomingStatus.PENDING_CONTRIBUTION,
                IncomingStatus.PENDING_REPLY,
            }
            for row in received
        ),
        to_approve=sum(row.status == IncomingStatus.PENDING_APPROVAL for row in outgoing),
        to_sign=sum(row.status == IncomingStatus.PENDING_SIGNATURE for row in outgoing),
        to_dispatch=sum(row.status == IncomingStatus.REGISTERED for row in outgoing),
        closed_with_reply=sum(row.status == IncomingStatus.CLOSED_WITH_REPLY for row in received),
        closed_without_reply=sum(
            row.status == IncomingStatus.CLOSED_WITHOUT_REPLY for row in received
        ),
        overdue=sum(metric.overdue for metric in metrics.values()),
        average_processing_days=sum(processing_days) / len(processing_days)
        if processing_days
        else None,
        average_dispatch_days=sum(dispatch_days) / len(dispatch_days) if dispatch_days else None,
        on_time_rate=(len(on_time) / len(with_due) * 100) if with_due else None,
        by_unit=sorted(metrics.values(), key=lambda metric: str(metric.unit_id)),
    )


def _visible_notification(user: UserContext, actor: User) -> ColumnElement[bool]:
    """Réévaluer les droits courants avant d’exposer une référence de courrier."""
    readable = (
        select(Correspondence.id)
        .where(
            Correspondence.id == Notification.correspondence_id,
            _readable_correspondence(user, actor),
        )
        .exists()
    )
    visibility = [Notification.correspondence_id.is_(None), readable]
    if _can_treat(user):
        # Une demande ouverte ne donne accès qu’à la contribution.
        contribution = (
            select(Assignment.id)
            .join(Correspondence, Correspondence.id == Assignment.correspondence_id)
            .join(
                ContributionRequest,
                and_(
                    ContributionRequest.correspondence_id == Correspondence.id,
                    ContributionRequest.target_unit_id == Assignment.organizational_unit_id,
                ),
            )
            .where(
                Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
                *_visible_task_filters(user, actor),
                Correspondence.id == Notification.correspondence_id,
                Correspondence.status == IncomingStatus.PENDING_CONTRIBUTION,
                Assignment.kind == AssignmentKind.CONTRIBUTION,
                ContributionRequest.status == ContributionStatus.REQUESTED,
            )
            .exists()
        )
        visibility.append(
            and_(Notification.notification_type == "CONTRIBUTION_REQUEST", contribution)
        )
    return and_(Notification.recipient_user_id == actor.id, or_(*visibility))


@app.get("/api/v1/notifications/unread-count", tags=["notifications"])
async def unread_notification_count(
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> int:
    actor = await _actor(session, user)
    query = (
        select(func.count())
        .select_from(Notification)
        .where(_visible_notification(user, actor), Notification.read_at.is_(None))
    )
    return await session.scalar(query) or 0


@app.get("/api/v1/notifications", response_model=list[NotificationResponse], tags=["notifications"])
async def list_notifications(
    unread_only: bool = Query(default=False),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    conditions = [_visible_notification(user, actor)]
    if unread_only:
        conditions.append(Notification.read_at.is_(None))
    rows = list(
        (
            await session.scalars(
                select(Notification)
                .where(and_(*conditions))
                .order_by(Notification.created_at.desc(), Notification.id.desc())
                .offset(offset)
                .limit(limit)
            )
        ).all()
    )
    await audit(session, actor.id, "NOTIFICATIONS_LISTED", "notification")
    await session.commit()
    return rows


@app.post(
    "/api/v1/notifications/{notification_id}/read",
    response_model=NotificationResponse,
    tags=["notifications"],
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    notification = await session.scalar(
        select(Notification)
        .where(
            Notification.id == notification_id,
            _visible_notification(user, actor),
        )
        .with_for_update()
    )
    if not notification:
        await audit(
            session, actor.id, "NOTIFICATION_READ_DENIED", "notification", str(notification_id)
        )
        await session.commit()
        raise HTTPException(status_code=404, detail="Notification introuvable")
    if notification.read_at is not None:
        return notification
    notification.read_at = datetime.now(UTC)
    await audit(session, actor.id, "NOTIFICATION_READ", "notification", str(notification.id))
    await session.commit()
    await session.refresh(notification)
    return notification


@app.get("/api/v1/dashboard", response_model=DashboardSummary, tags=["dashboard"])
async def dashboard(
    period_start: datetime | None = Query(default=None),
    period_end: datetime | None = Query(default=None),
    unit_id: uuid.UUID | None = Query(default=None),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    summary = await _dashboard_summary(session, user, period_start, period_end, unit_id)
    actor = await _actor(session, user)
    await audit(session, actor.id, "DASHBOARD_VIEWED", "dashboard")
    await session.commit()
    return summary


@app.get("/api/v1/reports/correspondences/export", tags=["reporting"])
async def export_correspondences(
    export_format: str = Query(default="csv", alias="format", pattern="^(csv|xlsx)$"),
    period_start: datetime | None = Query(default=None),
    period_end: datetime | None = Query(default=None),
    unit_id: uuid.UUID | None = Query(default=None),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    rows = await _report_rows(session, user, period_start, period_end, unit_id)
    actor = await _actor(session, user)
    await audit(session, actor.id, "CORRESPONDENCES_EXPORTED", "report")
    await session.commit()
    headers = [
        "reference",
        "type",
        "subject",
        "status",
        "registered_at",
        "due_at",
        "closed_at",
        "dispatched_at",
    ]

    def spreadsheet_text(value: str) -> str:
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value

    values = [
        [
            row.reference,
            row.type.value,
            spreadsheet_text(row.subject),
            row.status.value,
            row.registered_at.isoformat() if row.registered_at else "",
            row.due_at.isoformat() if row.due_at else "",
            row.closed_at.isoformat() if row.closed_at else "",
            dispatched_at.isoformat() if dispatched_at else "",
        ]
        for row, dispatched_at, _ in rows
    ]
    if export_format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(values)
        return Response(
            content=output.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=sysgec-correspondences.csv"},
        )
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Correspondances"
    sheet.append(headers)
    for value in values:
        sheet.append(value)
    output = io.BytesIO()
    workbook.save(output)
    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=sysgec-correspondences.xlsx"},
    )
