import csv
import io
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, File, HTTPException, Query, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import get_settings
from app.db import engine, get_session
from app.document_services import (
    ClamAVScanner,
    document_key,
    get_storage,
    sha256,
    validate_file,
)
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
    RoleCode,
    Signature,
    SignatureMode,
    User,
    WorkflowEvent,
)
from app.notification_services import (
    is_overdue,
    notify_user,
    users_for_roles,
)
from app.observability import metrics_payload
from app.schemas import (
    ArchiveCommand,
    ArchivedLink,
    ArchiveListItem,
    ArchiveResponse,
    AssignCommand,
    CloseWithoutReplyCommand,
    ContributionComplete,
    ContributionCreate,
    CopyAssignmentCommand,
    DashboardSummary,
    DashboardUnitMetric,
    DispatchOutgoing,
    DocumentResponse,
    IncomingCreate,
    IncomingResponse,
    IncomingScanArchiveCommand,
    InstructionCreate,
    MeResponse,
    NotificationResponse,
    OrganizationalUnitCreate,
    OrganizationalUnitResponse,
    OutgoingCreate,
    OutgoingResponse,
    OutgoingTransition,
    OutgoingVersionCreate,
    ReopenCommand,
    ReplyNumberCommand,
    SearchResult,
    SignOutgoing,
    TransitionCommand,
    UserContext,
)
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
    yield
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
):
    session.add(
        AuditLog(
            actor_user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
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
    )


def require_role(*roles: RoleCode):
    async def dependency(user: UserContext = Depends(current_user)) -> UserContext:
        if not any(role in user.roles for role in roles):
            raise HTTPException(status_code=403, detail="Habilitation insuffisante")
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


def _ensure_business_reader(
    user: UserContext, correspondence: Correspondence | None = None
) -> None:
    if any(role in {RoleCode.MAIL_OFFICE, RoleCode.ROUTING_AUTHORITY} for role in user.roles):
        return
    if (
        any(role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles)
        and user.unit_ids
        and (
            correspondence is None
            or (
                correspondence.responsible_unit_id
                and correspondence.responsible_unit_id in user.unit_ids
            )
        )
    ):
        return
    if not any(role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles):
        raise HTTPException(status_code=403, detail="Habilitation métier insuffisante")
    raise HTTPException(status_code=403, detail="Périmètre organisationnel insuffisant")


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
    if payload.received_at.tzinfo is None:
        raise HTTPException(status_code=422, detail="received_at doit inclure un fuseau horaire")
    now = datetime.now(UTC)
    reference = f"ARR-{now.year}-{uuid.uuid4().hex[:12].upper()}"
    db_user = await session.scalar(select(User).where(User.oidc_subject == user.subject))
    if not db_user or not db_user.is_active:
        raise HTTPException(status_code=403, detail="Utilisateur non provisionné ou désactivé")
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
    session.add(
        WorkflowEvent(
            correspondence_id=correspondence.id,
            actor_user_id=db_user.id,
            action="REGISTERED",
            previous_status=None,
            new_status=IncomingStatus.REGISTERED.value,
        )
    )
    await audit(
        session, db_user.id, "INCOMING_REGISTERED", "correspondence", str(correspondence.id)
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


@app.get("/api/v1/incoming", response_model=list[IncomingResponse], tags=["incoming"])
async def list_incoming(
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    _ensure_business_reader(user)
    conditions = [Correspondence.type == CorrespondenceType.INCOMING]
    if not any(role in {RoleCode.MAIL_OFFICE, RoleCode.ROUTING_AUTHORITY} for role in user.roles):
        if not user.unit_ids:
            raise HTTPException(status_code=403, detail="Périmètre organisationnel insuffisant")
        conditions.append(Correspondence.responsible_unit_id.in_(user.unit_ids))
    query = (
        select(Correspondence)
        .where(and_(*conditions))
        .order_by(Correspondence.registered_at.desc())
        .offset(offset)
        .limit(limit)
    )
    correspondences = list((await session.scalars(query)).all())
    result = [
        await _incoming_response(session, correspondence) for correspondence in correspondences
    ]
    await audit(session, None, "INCOMING_LISTED", "correspondence")
    await session.commit()
    return result


def _registered_replies(user: UserContext):
    return (
        select(OutgoingDetails)
        .join(Correspondence, Correspondence.id == OutgoingDetails.correspondence_id)
        .where(
            Correspondence.type == CorrespondenceType.OUTGOING,
            Correspondence.status.in_(
                [IncomingStatus.REGISTERED, IncomingStatus.DISPATCHED, IncomingStatus.CLOSED]
            ),
            Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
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
    _ensure_business_reader(user, correspondence)
    result = await _incoming_response(session, correspondence)
    replies = await session.scalars(
        _registered_replies(user)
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
    await audit(session, None, "INCOMING_READ", "correspondence", str(correspondence.id))
    await session.commit()
    return result


async def _actor(session: AsyncSession, user: UserContext) -> User:
    db_user = await session.scalar(select(User).where(User.oidc_subject == user.subject))
    if not db_user or not db_user.is_active:
        raise HTTPException(status_code=403, detail="Utilisateur non provisionné ou désactivé")
    return db_user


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
    session: AsyncSession, user: UserContext, target: OrganizationalUnit
) -> None:
    if not user.unit_ids or RoleCode.FUNCTIONAL_ADMIN in user.roles:
        return
    if not await _is_descendant_or_same(session, target.id, user.unit_ids):
        raise HTTPException(
            status_code=403,
            detail="Le courrier ne peut être orienté que vers une entité rattachée au périmètre",
        )


def _check_version(correspondence: Correspondence, expected: int) -> None:
    if correspondence.row_version != expected:
        raise HTTPException(status_code=409, detail="Version du courrier obsolète")


def _check_status(correspondence: Correspondence, *expected: IncomingStatus) -> None:
    if correspondence.status not in expected:
        raise HTTPException(
            status_code=409,
            detail=f"Transition impossible depuis l’état {correspondence.status.value}",
        )


def _check_unit_scope(user: UserContext, unit_id: uuid.UUID) -> None:
    if RoleCode.ROUTING_AUTHORITY in user.roles:
        return
    if unit_id not in user.unit_ids:
        raise HTTPException(status_code=403, detail="Périmètre organisationnel insuffisant")


async def _transition(
    session: AsyncSession,
    correspondence: Correspondence,
    actor: User,
    new_status: IncomingStatus,
    action: str,
) -> None:
    previous = correspondence.status.value
    correspondence.status = new_status
    correspondence.row_version += 1
    session.add(
        WorkflowEvent(
            correspondence_id=correspondence.id,
            actor_user_id=actor.id,
            action=action,
            previous_status=previous,
            new_status=new_status.value,
        )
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
    user: UserContext = Depends(require_role(RoleCode.ROUTING_AUTHORITY)),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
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
    await _transition(
        session, correspondence, actor, IncomingStatus.PENDING_ROUTING, "SUBMITTED_FOR_ROUTING"
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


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
):
    correspondence = await _locked_incoming(session, correspondence_id)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.PENDING_ROUTING)
    unit = await session.get(OrganizationalUnit, payload.organizational_unit_id)
    if not unit or not unit.is_active:
        raise HTTPException(status_code=400, detail="Entité responsable introuvable ou inactive")
    await _ensure_routing_target(session, user, unit)
    if payload.assigned_user_id:
        assigned_user = await session.get(User, payload.assigned_user_id)
        if not assigned_user or assigned_user.organizational_unit_id != unit.id:
            raise HTTPException(
                status_code=400,
                detail="L’utilisateur affecté doit appartenir à l’entité responsable",
            )
    actor = await _actor(session, user)
    active = await session.scalars(
        select(Assignment).where(
            Assignment.correspondence_id == correspondence.id,
            Assignment.kind == AssignmentKind.RESPONSIBLE,
            Assignment.status == AssignmentStatus.ACTIVE,
        )
    )
    now = datetime.now(UTC)
    for assignment in active:
        assignment.status = AssignmentStatus.ENDED
        assignment.ended_at = now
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
        "ASSIGNMENT",
        "Nouveau courrier affecté",
        f"Le courrier {correspondence.reference} vous a été affecté.",
        correspondence.id,
    )
    await _transition(session, correspondence, actor, IncomingStatus.ASSIGNED, "ASSIGNED")
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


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
):
    correspondence = await _locked_incoming(session, correspondence_id)
    _check_status(
        correspondence,
        IncomingStatus.PENDING_ROUTING,
        IncomingStatus.ASSIGNED,
        IncomingStatus.IN_PROGRESS,
    )
    unit = await session.get(OrganizationalUnit, payload.organizational_unit_id)
    if not unit or not unit.is_active:
        raise HTTPException(status_code=400, detail="Entité destinataire introuvable ou inactive")
    await _ensure_routing_target(session, user, unit)
    if payload.assigned_user_id:
        assigned_user = await session.get(User, payload.assigned_user_id)
        if not assigned_user or assigned_user.organizational_unit_id != unit.id:
            raise HTTPException(
                status_code=400,
                detail="L’utilisateur destinataire doit appartenir à l’entité destinataire",
            )
    actor = await _actor(session, user)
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
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.ASSIGNED)
    if not correspondence.responsible_unit_id:
        raise HTTPException(status_code=409, detail="Aucune entité responsable")
    if not any(role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles):
        raise HTTPException(status_code=403, detail="Habilitation de prise en charge insuffisante")
    _check_unit_scope(user, correspondence.responsible_unit_id)
    actor = await _actor(session, user)
    await _transition(session, correspondence, actor, IncomingStatus.IN_PROGRESS, "STARTED")
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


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
    if RoleCode.ROUTING_AUTHORITY not in user.roles:
        if not correspondence.responsible_unit_id:
            raise HTTPException(status_code=403, detail="Aucune entité dans le périmètre")
        if not any(role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles):
            raise HTTPException(status_code=403, detail="Habilitation insuffisante")
        _check_unit_scope(user, correspondence.responsible_unit_id)
    if payload.assignment_id:
        assignment = await session.get(Assignment, payload.assignment_id)
        if not assignment or assignment.correspondence_id != correspondence.id:
            raise HTTPException(status_code=400, detail="Affectation introuvable pour ce courrier")
    actor = await _actor(session, user)
    instruction = Instruction(
        correspondence_id=correspondence.id,
        assignment_id=payload.assignment_id,
        text=payload.text,
        due_at=payload.due_at,
        created_by=actor.id,
    )
    session.add(instruction)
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
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.IN_PROGRESS)
    if not correspondence.responsible_unit_id:
        raise HTTPException(status_code=409, detail="Aucune entité responsable")
    if not any(role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles):
        raise HTTPException(status_code=403, detail="Habilitation insuffisante")
    _check_unit_scope(user, correspondence.responsible_unit_id)
    target = await session.get(OrganizationalUnit, payload.target_unit_id)
    if not target or not target.is_active:
        raise HTTPException(status_code=400, detail="Entité contributrice introuvable ou inactive")
    actor = await _actor(session, user)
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
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


@app.post(
    "/api/v1/correspondences/{correspondence_id}/complete-contribution",
    response_model=IncomingResponse,
    tags=["workflow"],
)
async def complete_contribution(
    correspondence_id: uuid.UUID,
    payload: ContributionComplete,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    correspondence = await _locked_incoming(session, correspondence_id)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.PENDING_CONTRIBUTION)
    contribution = await session.scalar(
        select(ContributionRequest)
        .where(
            ContributionRequest.correspondence_id == correspondence.id,
            ContributionRequest.status == ContributionStatus.REQUESTED,
        )
        .order_by(ContributionRequest.created_at.desc())
    )
    if not contribution:
        raise HTTPException(status_code=409, detail="Aucune contribution en attente")
    _check_unit_scope(user, contribution.target_unit_id)
    actor = await _actor(session, user)
    contribution.status = ContributionStatus.COMPLETED
    contribution.response_text = payload.response_text
    contribution.completed_at = datetime.now(UTC)
    assignment = await session.scalar(
        select(Assignment).where(
            Assignment.correspondence_id == correspondence.id,
            Assignment.organizational_unit_id == contribution.target_unit_id,
            Assignment.kind == AssignmentKind.CONTRIBUTION,
            Assignment.status == AssignmentStatus.ACTIVE,
        )
    )
    if assignment:
        assignment.status = AssignmentStatus.COMPLETED
        assignment.ended_at = datetime.now(UTC)
    await _transition(
        session, correspondence, actor, IncomingStatus.IN_PROGRESS, "CONTRIBUTION_COMPLETED"
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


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
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.IN_PROGRESS)
    if not correspondence.responsible_unit_id or not any(
        role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles
    ):
        raise HTTPException(status_code=403, detail="Habilitation insuffisante")
    _check_unit_scope(user, correspondence.responsible_unit_id)
    actor = await _actor(session, user)
    await _transition(
        session, correspondence, actor, IncomingStatus.PENDING_REPLY, "REPLY_PREPARED"
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


def _ensure_reply_handler(user: UserContext, correspondence: Correspondence) -> None:
    if correspondence.responsible_unit_id not in user.unit_ids or not any(
        role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles
    ):
        raise HTTPException(status_code=403, detail="Habilitation insuffisante")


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
    _ensure_reply_handler(user, correspondence)
    _check_status(correspondence, IncomingStatus.PENDING_REPLY)
    outgoing = await session.scalar(
        _registered_replies(user).where(
            OutgoingDetails.official_number == payload.official_number.strip().upper()
        )
    )
    if outgoing is None:
        raise HTTPException(status_code=404, detail="Réponse enregistrée introuvable")
    existing = await session.scalar(
        select(CorrespondenceLink.id).where(
            CorrespondenceLink.source_id == outgoing.correspondence_id,
            CorrespondenceLink.target_id == correspondence.id,
            CorrespondenceLink.relation == "REPLY_TO",
        )
    )
    if existing is not None:
        return
    _check_version(correspondence, payload.expected_row_version)
    actor = await _actor(session, user)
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
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    correspondence = await _locked_incoming(session, correspondence_id)
    _ensure_reply_handler(user, correspondence)
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.PENDING_REPLY)
    link_id = await session.scalar(
        _registered_replies(user)
        .with_only_columns(CorrespondenceLink.id)
        .join(
            CorrespondenceLink,
            CorrespondenceLink.source_id == OutgoingDetails.correspondence_id,
        )
        .join(Dispatch, Dispatch.correspondence_id == OutgoingDetails.correspondence_id)
        .where(
            CorrespondenceLink.target_id == correspondence.id,
            CorrespondenceLink.relation == "REPLY_TO",
            OutgoingDetails.official_number == payload.official_number.strip().upper(),
            Correspondence.status.in_([IncomingStatus.DISPATCHED, IncomingStatus.CLOSED]),
            Dispatch.dispatched_at <= datetime.now(UTC),
            func.length(func.trim(Dispatch.proof_reference)) > 0,
        )
        .limit(1)
    )
    if link_id is None:
        raise HTTPException(status_code=409, detail="La réponse rattachée doit être expédiée")
    actor = await _actor(session, user)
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
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.IN_PROGRESS)
    if not correspondence.responsible_unit_id:
        raise HTTPException(status_code=409, detail="Aucune entité responsable")
    permitted = RoleCode.ROUTING_AUTHORITY in user.roles or any(
        role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles
    )
    if not permitted:
        raise HTTPException(status_code=403, detail="Habilitation insuffisante")
    _check_unit_scope(user, correspondence.responsible_unit_id)
    actor = await _actor(session, user)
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
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


def _ensure_outgoing_reader(user: UserContext) -> None:
    allowed = {
        RoleCode.MAIL_OFFICE,
        RoleCode.ROUTING_AUTHORITY,
        RoleCode.UNIT_MANAGER,
        RoleCode.CASE_OFFICER,
        RoleCode.APPROVER,
        RoleCode.SIGNATORY,
    }
    if not any(role in allowed for role in user.roles):
        raise HTTPException(status_code=403, detail="Habilitation courrier départ insuffisante")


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
    )
    if not details or not version:
        raise HTTPException(status_code=500, detail="Courrier départ incohérent")
    return OutgoingResponse(
        content_text=version.content_text,
        archive_status=correspondence.archive_status,
        id=correspondence.id,
        type=correspondence.type,
        reference=correspondence.reference,
        official_number=details.official_number,
        subject=correspondence.subject,
        summary=correspondence.summary,
        status=correspondence.status,
        origin=details.origin,
        row_version=correspondence.row_version,
        current_version_id=version.id,
        current_version_number=version.version_number,
        current_version_locked=version.is_locked,
    )


async def _locked_outgoing(session: AsyncSession, correspondence_id: uuid.UUID) -> Correspondence:
    correspondence = await session.scalar(
        select(Correspondence)
        .where(
            Correspondence.id == correspondence_id,
            Correspondence.type == CorrespondenceType.OUTGOING,
        )
        .with_for_update()
    )
    if not correspondence:
        raise HTTPException(status_code=404, detail="Courrier départ introuvable")
    return correspondence


async def _outgoing_version(session: AsyncSession, correspondence_id: uuid.UUID) -> DocumentVersion:
    version = await session.scalar(
        select(DocumentVersion)
        .where(DocumentVersion.correspondence_id == correspondence_id)
        .order_by(DocumentVersion.version_number.desc())
    )
    if not version:
        raise HTTPException(status_code=409, detail="Aucune version documentaire")
    return version


async def _outgoing_transition(
    session: AsyncSession,
    correspondence: Correspondence,
    actor: User,
    new_status: IncomingStatus,
    action: str,
) -> None:
    previous = correspondence.status.value
    correspondence.status = new_status
    correspondence.row_version += 1
    session.add(
        WorkflowEvent(
            correspondence_id=correspondence.id,
            actor_user_id=actor.id,
            action=action,
            previous_status=previous,
            new_status=new_status.value,
        )
    )
    await audit(session, actor.id, action, "correspondence", str(correspondence.id))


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
    if not any(
        role in {RoleCode.MAIL_OFFICE, RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}
        for role in user.roles
    ):
        raise HTTPException(status_code=403, detail="Habilitation de création insuffisante")
    actor = await _actor(session, user)
    reference = f"DEP-PROJET-{uuid.uuid4().hex[:12].upper()}"
    correspondence = Correspondence(
        type=CorrespondenceType.OUTGOING,
        reference=reference,
        subject=payload.subject,
        summary=payload.summary,
        letter_date=payload.letter_date,
        status=IncomingStatus.DRAFT,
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
    for incoming_id in payload.reply_to_ids:
        incoming = await session.get(Correspondence, incoming_id)
        if not incoming or incoming.type != CorrespondenceType.INCOMING:
            raise HTTPException(status_code=400, detail="Courrier arrivé lié introuvable")
        session.add(
            CorrespondenceLink(
                source_id=correspondence.id,
                target_id=incoming.id,
                relation="REPLY_TO",
                created_by=actor.id,
            )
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
    session.add(
        WorkflowEvent(
            correspondence_id=correspondence.id,
            actor_user_id=actor.id,
            action="OUTGOING_CREATED",
            new_status=IncomingStatus.DRAFT.value,
        )
    )
    await audit(session, actor.id, "OUTGOING_CREATED", "correspondence", str(correspondence.id))
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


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


def _ensure_document_access(user: UserContext, correspondence: Correspondence) -> None:
    if correspondence.type == CorrespondenceType.INCOMING:
        _ensure_business_reader(user, correspondence)
    else:
        _ensure_outgoing_reader(user)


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
            OcrStatus.QUEUED
            if clean and mime_type in {"application/pdf", "image/jpeg", "image/png", "image/tiff"}
            else OcrStatus.NOT_REQUESTED
        ),
        failure_reason=scan_error,
        created_by=actor.id,
        quarantined_at=None if clean else datetime.now(UTC),
    )
    session.add(document)
    await audit(session, actor.id, "DOCUMENT_UPLOADED", "document", str(document.id))
    return document


async def _queue_document_ocr(session: AsyncSession, document: Document) -> None:
    if document.ocr_status == OcrStatus.QUEUED and get_settings().celery_enabled:
        try:
            from app.worker import process_document_ocr

            process_document_ocr.delay(str(document.id))
        except Exception:
            document.failure_reason = "Publication de la tâche OCR échouée"
            await session.commit()


@app.post(
    "/api/v1/correspondences/{correspondence_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["documents"],
)
async def upload_document(
    correspondence_id: uuid.UUID,
    file: UploadFile = File(...),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    correspondence = await session.get(Correspondence, correspondence_id)
    if not correspondence:
        raise HTTPException(status_code=404, detail="Courrier introuvable")
    _ensure_document_access(user, correspondence)
    actor = await _actor(session, user)
    document = await _store_uploaded_document(session, correspondence, actor, file, storage)
    await session.commit()
    await session.refresh(document)
    await _queue_document_ocr(session, document)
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
    await audit(
        session,
        actor.id,
        "INCOMING_SCAN_ARCHIVED",
        "correspondence",
        str(correspondence.id),
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _incoming_response(session, correspondence)


@app.post(
    "/api/v1/documents/{document_id}/retry-ocr",
    response_model=DocumentResponse,
    tags=["documents"],
)
async def retry_ocr(
    document_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    document, correspondence = await _document_correspondence(session, document_id)
    _ensure_document_access(user, correspondence)
    if document.security_status != DocumentSecurityStatus.CLEAN:
        raise HTTPException(status_code=423, detail="Document non disponible")
    actor = await _actor(session, user)
    document.ocr_status = OcrStatus.QUEUED
    document.failure_reason = None
    await audit(session, actor.id, "DOCUMENT_OCR_RETRIED", "document", str(document.id))
    await session.commit()
    return document


@app.get("/api/v1/documents/{document_id}/download", tags=["documents"])
async def download_document(
    document_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    document, correspondence = await _document_correspondence(session, document_id)
    _ensure_document_access(user, correspondence)
    if document.security_status != DocumentSecurityStatus.CLEAN:
        raise HTTPException(status_code=423, detail="Document en quarantaine ou non validé")
    actor = await _actor(session, user)
    url = storage.presigned_get_url(document.storage_key, get_settings().storage_presign_seconds)
    await audit(session, actor.id, "DOCUMENT_DOWNLOADED", "document", str(document.id))
    await session.commit()
    return {"url": url, "expires_in": get_settings().storage_presign_seconds}


@app.get("/api/v1/search", response_model=list[SearchResult], tags=["search"])
async def search_correspondences(
    q: str = Query(min_length=2, max_length=200),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    incoming_global = any(
        role in {RoleCode.MAIL_OFFICE, RoleCode.ROUTING_AUTHORITY} for role in user.roles
    )
    outgoing_global = any(
        role
        in {
            RoleCode.MAIL_OFFICE,
            RoleCode.ROUTING_AUTHORITY,
            RoleCode.APPROVER,
            RoleCode.SIGNATORY,
        }
        for role in user.roles
    )
    unit_reader = any(role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles)
    if not incoming_global and not outgoing_global and not (unit_reader and user.unit_ids):
        raise HTTPException(status_code=403, detail="Habilitation de recherche insuffisante")
    pattern = f"%{q}%"
    metadata_match = or_(
        Correspondence.reference.ilike(pattern),
        Correspondence.subject.ilike(pattern),
        Correspondence.summary.ilike(pattern),
    )
    if session.bind and session.bind.dialect.name == "postgresql":
        document_match = func.to_tsvector("simple", func.coalesce(Document.normalized_text, "")).op(
            "@@"
        )(func.plainto_tsquery("simple", q))
    else:
        document_match = Document.normalized_text.ilike(pattern)
    text_match = or_(metadata_match, document_match)
    query = (
        select(Correspondence)
        .outerjoin(Document, Document.correspondence_id == Correspondence.id)
        .where(text_match)
        .where(
            or_(
                and_(Correspondence.type == CorrespondenceType.INCOMING, incoming_global),
                and_(Correspondence.type == CorrespondenceType.OUTGOING, outgoing_global),
                and_(
                    unit_reader,
                    Correspondence.responsible_unit_id.in_(user.unit_ids or [uuid.uuid4()]),
                ),
            )
        )
        .distinct()
        .order_by(Correspondence.updated_at.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = list((await session.scalars(query)).all())
    result = [
        SearchResult(
            correspondence_id=row.id,
            correspondence_type=row.type,
            reference=row.reference,
            subject=row.subject,
            status=row.status.value,
            snippet=(row.summary or row.subject)[:240],
        )
        for row in rows
    ]
    await audit(session, None, "SEARCH_EXECUTED", "correspondence")
    await session.commit()
    return result


@app.post(
    "/api/v1/correspondences/{correspondence_id}/archive",
    response_model=ArchiveResponse,
    tags=["archive"],
)
async def archive_correspondence(
    correspondence_id: uuid.UUID,
    payload: ArchiveCommand,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    if not any(role in {RoleCode.MAIL_OFFICE, RoleCode.ROUTING_AUTHORITY} for role in user.roles):
        raise HTTPException(status_code=403, detail="Habilitation d’archivage insuffisante")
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
    final_document_id = payload.final_document_id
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
    actor = await _actor(session, user)
    correspondence.archive_status = "ARCHIVED"
    record = ArchiveRecord(
        correspondence_id=correspondence.id,
        retention_rule=payload.retention_rule,
        physical_location=payload.physical_location,
        final_document_id=final_document_id,
        created_by=actor.id,
    )
    session.add(record)
    await audit(
        session,
        actor.id,
        "CORRESPONDENCE_ARCHIVED",
        "correspondence",
        str(correspondence.id),
    )
    await session.commit()
    await session.refresh(record)
    return record


def _readable_archives(user: UserContext):
    query = select(ArchiveRecord, Correspondence).join(Correspondence)
    if any(role in {RoleCode.MAIL_OFFICE, RoleCode.ROUTING_AUTHORITY} for role in user.roles):
        return query
    if RoleCode.ARCHIVE_READER not in user.roles:
        raise HTTPException(status_code=403, detail="Habilitation d’archives insuffisante")
    return query.where(
        Correspondence.responsible_unit_id.in_(user.unit_ids),
        Correspondence.confidentiality == ConfidentialityLevel.NORMAL,
    )


@app.get("/api/v1/archive", response_model=list[ArchiveListItem], tags=["archive"])
async def list_archive(
    user: UserContext = Depends(current_user), session: AsyncSession = Depends(get_session)
):
    rows = await session.execute(
        _readable_archives(user).order_by(ArchiveRecord.archived_at.desc())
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
        links = await session.scalars(
            select(CorrespondenceLink)
            .where(
                CorrespondenceLink.source_id.in_(items),
                CorrespondenceLink.target_id.in_(items),
                CorrespondenceLink.relation == "REPLY_TO",
            )
            .order_by(CorrespondenceLink.created_at, CorrespondenceLink.id)
        )
        for link in links:
            outgoing, incoming = items[link.source_id], items[link.target_id]
            incoming.links.append(
                ArchivedLink(
                    correspondence_id=outgoing.correspondence_id,
                    reference=outgoing.reference,
                    label="Réponse",
                )
            )
            outgoing.links.append(
                ArchivedLink(
                    correspondence_id=incoming.correspondence_id,
                    reference=incoming.reference,
                    label="Courrier initial",
                )
            )
    await audit(session, None, "ARCHIVE_LISTED", "archive")
    await session.commit()
    return list(items.values())


@app.post(
    "/api/v1/archive/{correspondence_id}/document",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["archive"],
)
async def add_archived_scan(
    correspondence_id: uuid.UUID,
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
    await audit(session, actor.id, "ARCHIVE_SCAN_ADDED", "document", str(document.id))
    await session.commit()
    await _queue_document_ocr(session, document)


@app.get("/api/v1/archive/{correspondence_id}/document", tags=["archive"])
async def download_archived_document(
    correspondence_id: uuid.UUID,
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage=Depends(get_storage),
):
    record = await session.scalar(
        _readable_archives(user).where(ArchiveRecord.correspondence_id == correspondence_id)
    )
    if not record or not record.final_document_id:
        raise HTTPException(status_code=404, detail="Document final indisponible")
    document = await session.get(Document, record.final_document_id)
    if not document or document.correspondence_id != correspondence_id:
        raise HTTPException(status_code=404, detail="Document final indisponible")
    if document.security_status != DocumentSecurityStatus.CLEAN:
        raise HTTPException(status_code=423, detail="Document final non validé")
    try:
        content = storage.get(document.storage_key)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Document final inaccessible") from exc
    actor = await _actor(session, user)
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
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    if RoleCode.FUNCTIONAL_ADMIN not in user.roles and RoleCode.AUDITOR not in user.roles:
        raise HTTPException(status_code=403, detail="Autorisation exceptionnelle requise")
    record = await session.scalar(
        select(ArchiveRecord).where(ArchiveRecord.correspondence_id == correspondence_id)
    )
    correspondence = await session.get(Correspondence, correspondence_id)
    if not record or not correspondence:
        raise HTTPException(status_code=404, detail="Archive introuvable")
    actor = await _actor(session, user)
    record.reopened_at = datetime.now(UTC)
    record.reopened_reason = payload.reason
    correspondence.archive_status = "REOPENED"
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
):
    _ensure_outgoing_reader(user)
    rows = list(
        (
            await session.scalars(
                select(Correspondence)
                .where(Correspondence.type == CorrespondenceType.OUTGOING)
                .order_by(Correspondence.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        ).all()
    )
    result = [await _outgoing_response(session, row) for row in rows]
    await audit(session, None, "OUTGOING_LISTED", "correspondence")
    await session.commit()
    return result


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
    _check_version(correspondence, payload.expected_row_version)
    _check_status(correspondence, IncomingStatus.DRAFT, IncomingStatus.RETURNED)
    if not any(
        role in {RoleCode.MAIL_OFFICE, RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}
        for role in user.roles
    ):
        raise HTTPException(status_code=403, detail="Habilitation de soumission insuffisante")
    version = await _outgoing_version(session, correspondence.id)
    if version.kind != DocumentVersionKind.DRAFT or not version.content_text:
        raise HTTPException(status_code=409, detail="Une version brouillon non vide est requise")
    actor = await _actor(session, user)
    approvers = [recipient.id for recipient in await users_for_roles(session, {RoleCode.APPROVER})]
    await _notify_recipients(
        session,
        approvers,
        "APPROVAL_REQUEST",
        "Validation demandée",
        f"Le courrier {correspondence.reference} attend votre validation.",
        correspondence.id,
    )
    await _outgoing_transition(
        session, correspondence, actor, IncomingStatus.PENDING_APPROVAL, "SUBMITTED_FOR_APPROVAL"
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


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
    _check_status(correspondence, IncomingStatus.DRAFT, IncomingStatus.RETURNED)
    if not any(
        role in {RoleCode.MAIL_OFFICE, RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}
        for role in user.roles
    ):
        raise HTTPException(status_code=403, detail="Habilitation de rédaction insuffisante")
    actor = await _actor(session, user)
    previous = await _outgoing_version(session, correspondence.id)
    if previous.is_locked:
        raise HTTPException(status_code=409, detail="La version courante est verrouillée")
    version = DocumentVersion(
        correspondence_id=correspondence.id,
        version_number=previous.version_number + 1,
        kind=DocumentVersionKind.DRAFT,
        content_text=payload.content_text,
        mime_type="text/plain",
        created_by=actor.id,
    )
    session.add(version)
    await audit(
        session, actor.id, "OUTGOING_VERSION_CREATED", "correspondence", str(correspondence.id)
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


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
    if RoleCode.APPROVER not in user.roles:
        raise HTTPException(status_code=403, detail="Habilitation d’approbation insuffisante")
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
    await _outgoing_transition(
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
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


@app.post(
    "/api/v1/outgoing/{correspondence_id}/approve",
    response_model=OutgoingResponse,
    tags=["outgoing-workflow"],
)
async def approve_outgoing(
    correspondence_id: uuid.UUID,
    payload: OutgoingTransition,
    user: UserContext = Depends(current_user),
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
    user: UserContext = Depends(current_user),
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
    await _outgoing_transition(
        session, correspondence, actor, IncomingStatus.PENDING_SIGNATURE, "SIGNATURE_REQUESTED"
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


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
    await _outgoing_transition(
        session, correspondence, actor, IncomingStatus.SIGNED, "SIGNED_MANUSCRIPT_DEPOSITED"
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


async def _next_official_number(session: AsyncSession) -> str:
    year = datetime.now(UTC).year
    sequence = await session.scalar(
        select(NumberingSequence)
        .where(NumberingSequence.prefix == "DEP", NumberingSequence.year == year)
        .with_for_update()
    )
    if not sequence:
        sequence = NumberingSequence(prefix="DEP", year=year, last_value=0)
        session.add(sequence)
        await session.flush()
    sequence.last_value += 1
    return f"DEP-{year}-{sequence.last_value:06d}"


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
    signed_version = await _outgoing_version(session, correspondence.id)
    if (
        signed_version.kind != DocumentVersionKind.SIGNED
        or not signed_version.is_locked
        or not signed_version.scanned_at
        or not signed_version.archived_at
    ):
        raise HTTPException(
            status_code=409,
            detail="La validation nécessite le scan et l’archivage du document signé",
        )
    details.official_number = await _next_official_number(session)
    correspondence.reference = details.official_number
    await _outgoing_transition(
        session, correspondence, actor, IncomingStatus.REGISTERED, "REGISTERED_OFFICIALLY"
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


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
    session.add(
        Dispatch(
            correspondence_id=correspondence.id,
            proof_reference=payload.proof_reference,
            dispatched_at=payload.dispatched_at,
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
    await _outgoing_transition(
        session, correspondence, actor, IncomingStatus.DISPATCHED, "DISPATCHED"
    )
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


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
    await _outgoing_transition(session, correspondence, actor, IncomingStatus.CLOSED, "CLOSED")
    await session.commit()
    await session.refresh(correspondence)
    return await _outgoing_response(session, correspondence)


REPORT_GLOBAL_ROLES = {
    RoleCode.MAIL_OFFICE,
    RoleCode.ROUTING_AUTHORITY,
    RoleCode.FUNCTIONAL_ADMIN,
    RoleCode.AUDITOR,
}


def _ensure_reporting_reader(user: UserContext) -> None:
    if any(role in REPORT_GLOBAL_ROLES for role in user.roles):
        return
    if any(role in {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER} for role in user.roles):
        if user.unit_ids:
            return
    raise HTTPException(status_code=403, detail="Habilitation de reporting insuffisante")


async def _report_rows(
    session: AsyncSession,
    user: UserContext,
    period_start: datetime | None,
    period_end: datetime | None,
    unit_id: uuid.UUID | None = None,
) -> list[Correspondence]:
    conditions = []
    if period_start:
        conditions.append(Correspondence.registered_at >= period_start)
    if period_end:
        conditions.append(Correspondence.registered_at <= period_end)
    requested_units = [unit_id] if unit_id else user.unit_ids
    if not any(role in REPORT_GLOBAL_ROLES for role in user.roles):
        if not requested_units or any(item not in user.unit_ids for item in requested_units):
            raise HTTPException(status_code=403, detail="Périmètre organisationnel insuffisant")
        conditions.append(Correspondence.responsible_unit_id.in_(requested_units))
    elif unit_id:
        conditions.append(Correspondence.responsible_unit_id == unit_id)
    query = select(Correspondence)
    if conditions:
        query = query.where(and_(*conditions))
    return list((await session.scalars(query.order_by(Correspondence.registered_at))).all())


async def _dashboard_summary(
    session: AsyncSession,
    user: UserContext,
    period_start: datetime | None,
    period_end: datetime | None,
    unit_id: uuid.UUID | None,
) -> DashboardSummary:
    rows = await _report_rows(session, user, period_start, period_end, unit_id)
    closed_statuses = {
        IncomingStatus.CLOSED,
        IncomingStatus.CLOSED_WITH_REPLY,
        IncomingStatus.CLOSED_WITHOUT_REPLY,
    }
    received = [row for row in rows if row.type == CorrespondenceType.INCOMING]
    sent = [row for row in rows if row.type == CorrespondenceType.OUTGOING]
    closed = [row for row in rows if row.closed_at]
    with_due = [row for row in closed if row.due_at]
    on_time = [row for row in with_due if row.closed_at <= row.due_at]
    processing_days = [
        (row.closed_at - row.registered_at).total_seconds() / 86400
        for row in closed
        if row.registered_at and row.closed_at
    ]
    by_unit_ids = {row.responsible_unit_id for row in rows if row.responsible_unit_id}
    units = {}
    if by_unit_ids:
        units = {
            unit.id: unit.name
            for unit in (
                await session.scalars(
                    select(OrganizationalUnit).where(OrganizationalUnit.id.in_(by_unit_ids))
                )
            ).all()
        }
    metrics = []
    for current_unit_id in sorted(by_unit_ids, key=str):
        unit_rows = [row for row in rows if row.responsible_unit_id == current_unit_id]
        metrics.append(
            DashboardUnitMetric(
                unit_id=current_unit_id,
                unit_name=units.get(current_unit_id, "Entité inconnue"),
                received=sum(row.type == CorrespondenceType.INCOMING for row in unit_rows),
                sent=sum(row.type == CorrespondenceType.OUTGOING for row in unit_rows),
                open=sum(row.status not in closed_statuses for row in unit_rows),
                overdue=sum(is_overdue(row) for row in unit_rows),
            )
        )
    return DashboardSummary(
        period_start=period_start,
        period_end=period_end,
        received=len(received),
        sent=len(sent),
        to_route=sum(row.status == IncomingStatus.PENDING_ROUTING for row in rows),
        in_progress=sum(
            row.status
            in {
                IncomingStatus.IN_PROGRESS,
                IncomingStatus.PENDING_CONTRIBUTION,
                IncomingStatus.PENDING_REPLY,
            }
            for row in rows
        ),
        to_approve=sum(row.status == IncomingStatus.PENDING_APPROVAL for row in rows),
        to_sign=sum(row.status == IncomingStatus.PENDING_SIGNATURE for row in rows),
        to_dispatch=sum(row.status == IncomingStatus.REGISTERED for row in sent),
        closed_with_reply=sum(row.status == IncomingStatus.CLOSED_WITH_REPLY for row in rows),
        closed_without_reply=sum(row.status == IncomingStatus.CLOSED_WITHOUT_REPLY for row in rows),
        overdue=sum(is_overdue(row) for row in rows),
        average_processing_days=(sum(processing_days) / len(processing_days))
        if processing_days
        else None,
        on_time_rate=(len(on_time) / len(with_due) * 100) if with_due else None,
        by_unit=metrics,
    )


@app.get("/api/v1/notifications", response_model=list[NotificationResponse], tags=["notifications"])
async def list_notifications(
    unread_only: bool = Query(default=False),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    actor = await _actor(session, user)
    conditions = [Notification.recipient_user_id == actor.id]
    if unread_only:
        conditions.append(Notification.read_at.is_(None))
    rows = list(
        (
            await session.scalars(
                select(Notification)
                .where(and_(*conditions))
                .order_by(Notification.created_at.desc())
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
        select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_user_id == actor.id,
        )
    )
    if not notification:
        raise HTTPException(status_code=404, detail="Notification introuvable")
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
    _ensure_reporting_reader(user)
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
    _ensure_reporting_reader(user)
    rows = await _report_rows(session, user, period_start, period_end, unit_id)
    actor = await _actor(session, user)
    await audit(session, actor.id, "CORRESPONDENCES_EXPORTED", "report")
    await session.commit()
    headers = ["reference", "type", "subject", "status", "registered_at", "due_at", "closed_at"]
    values = [
        [
            row.reference,
            row.type.value,
            row.subject,
            row.status.value,
            row.registered_at.isoformat() if row.registered_at else "",
            row.due_at.isoformat() if row.due_at else "",
            row.closed_at.isoformat() if row.closed_at else "",
        ]
        for row in rows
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
