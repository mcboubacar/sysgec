"""Historique des interventions métier du compte connecté."""

from datetime import UTC, date, datetime, time
from uuid import UUID

from sqlalchemy import ColumnElement, Select, String, and_, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Assignment,
    AssignmentKind,
    AssignmentStatus,
    ConfidentialityLevel,
    Contact,
    Correspondence,
    CorrespondenceParty,
    CorrespondenceType,
    OrganizationalUnit,
    RoleCode,
    User,
    WorkflowEvent,
)
from app.schemas import UserContext

# Les files collectives sont des destinations en soi. Ne jamais leur attribuer
# a posteriori le nom d'un agent qui a traité le courrier plus tard.
DESTINATIONS = {
    "REGISTERED": "Bureau du courrier",
    "INCOMING_SCAN_ARCHIVED": "Dossier du courrier entrant",
    "SUBMITTED_FOR_ROUTING": "Autorité de ventilation",
    "CONTRIBUTION_COMPLETED": "Unité responsable",
    "REPLY_PREPARED": "Projet de réponse",
    "REPLY_LINKED": "Dossier du courrier entrant",
    "CLOSED_WITH_REPLY": "Bureau du courrier · archivage",
    "CLOSED_WITHOUT_REPLY": "Bureau du courrier · archivage",
    "OUTGOING_CREATED": "Brouillons",
    "OUTGOING_VERSION_CREATED": "Brouillons",
    "SUBMITTED_FOR_APPROVAL": "Approbateur",
    "APPROVED": "Approbateur · transmission à la signature",
    "RETURNED_FOR_CORRECTION": "Auteur du projet",
    "SIGNATURE_REQUESTED": "Signataire",
    "SIGNED_MANUSCRIPT_DEPOSITED": "Bureau du courrier",
    "REGISTERED_OFFICIALLY": "Bureau du courrier · expédition",
    "CLOSED": "Bureau du courrier · archivage",
    "CORRESPONDENCE_ARCHIVED": "Archives",
    "ARCHIVE_SCAN_ADDED": "Archives",
    "ARCHIVE_REOPENED": "Dossier rouvert",
}
ACTIONS = set(DESTINATIONS) | {
    "ASSIGNED",
    "REASSIGNED",
    "COPY_ASSIGNED",
    "STARTED",
    "CONTRIBUTION_REQUESTED",
    "INSTRUCTION_ADDED",
    "DISPATCHED",
}


def unit_label(unit: OrganizationalUnit, recipient: User | None = None) -> str:
    label = f"{unit.name} ({unit.code})"
    return f"{label} · {recipient.display_name}" if recipient else label


async def assignment_label(session: AsyncSession, assignment: Assignment) -> str | None:
    unit = await session.get(OrganizationalUnit, assignment.organizational_unit_id)
    recipient = (
        await session.get(User, assignment.assigned_user_id)
        if assignment.assigned_user_id
        else None
    )
    return unit_label(unit, recipient) if unit else None


async def dispatch_label(session: AsyncSession, correspondence_id: UUID) -> str | None:
    recipients = await session.scalars(
        select(Contact)
        .join(CorrespondenceParty, CorrespondenceParty.contact_id == Contact.id)
        .where(
            CorrespondenceParty.correspondence_id == correspondence_id,
            CorrespondenceParty.role == "RECIPIENT",
        )
        .order_by(Contact.name, Contact.id)
    )
    return (
        " · ".join(f"{r.name} ({r.organization})" if r.organization else r.name for r in recipients)
        or None
    )


def record_event(
    session: AsyncSession,
    correspondence: Correspondence,
    actor: User,
    action: str,
    *,
    destination: str | None = None,
    previous_status: str | None = None,
    new_status: str | None = None,
) -> None:
    session.add(
        WorkflowEvent(
            correspondence_id=correspondence.id,
            actor_user_id=actor.id,
            action=action,
            destination=destination or DESTINATIONS.get(action),
            previous_status=previous_status,
            new_status=new_status,
        )
    )


def _completed_intervention(user: UserContext, actor: User) -> ColumnElement[bool]:
    """Résumé sans droit de réouverture pour une tâche terminée hors registre personnel."""
    actions: list[str] = []
    if RoleCode.APPROVER in user.roles:
        actions.extend(["APPROVED", "RETURNED_FOR_CORRECTION", "SIGNATURE_REQUESTED"])
    if RoleCode.SIGNATORY in user.roles:
        actions.append("SIGNED_MANUSCRIPT_DEPOSITED")
    if RoleCode.MAIL_OFFICE in user.roles:
        actions.extend(["REGISTERED_OFFICIALLY", "DISPATCHED", "CLOSED", "CORRESPONDENCE_ARCHIVED"])
    conditions = [
        and_(Correspondence.type == CorrespondenceType.OUTGOING, WorkflowEvent.action.in_(actions))
    ]
    if {RoleCode.CASE_OFFICER, RoleCode.UNIT_MANAGER}.intersection(user.roles):
        conditions.append(
            and_(
                WorkflowEvent.action == "CONTRIBUTION_COMPLETED",
                select(Assignment.id)
                .where(
                    Assignment.correspondence_id == Correspondence.id,
                    Assignment.kind == AssignmentKind.CONTRIBUTION,
                    Assignment.status == AssignmentStatus.COMPLETED,
                    Assignment.organizational_unit_id.in_(user.unit_ids),
                    or_(
                        Assignment.assigned_user_id.is_(None),
                        Assignment.assigned_user_id == actor.id,
                    ),
                    Assignment.ended_at.is_not(None),
                    Assignment.assigned_at <= WorkflowEvent.created_at,
                    Assignment.ended_at >= WorkflowEvent.created_at,
                )
                .exists(),
            )
        )
    return and_(Correspondence.confidentiality == ConfidentialityLevel.NORMAL, or_(*conditions))


def history_query(
    user: UserContext,
    actor: User,
    readable: ColumnElement[bool],
    *,
    date_from: date | None,
    date_to: date | None,
    reference: str | None,
    action: str | None,
    destination: str | None,
    offset: int,
    limit: int,
) -> Select:
    """Limiter à l'acteur et appliquer les habilitations avant filtrage et pagination."""
    events = (
        select(
            WorkflowEvent.id,
            WorkflowEvent.created_at,
            WorkflowEvent.action,
            Correspondence.type.label("correspondence_type"),
            Correspondence.id.label("correspondence_id"),
            Correspondence.reference,
            case(
                (Correspondence.archive_status == "ARCHIVED", "ARCHIVED"),
                else_=cast(Correspondence.status, String),
            ).label("status"),
            func.coalesce(
                WorkflowEvent.destination, case(DESTINATIONS, value=WorkflowEvent.action)
            ).label("destination"),
            readable.label("can_open"),
            _completed_intervention(user, actor).label("can_summarize"),
        )
        .join(Correspondence, Correspondence.id == WorkflowEvent.correspondence_id)
        .where(
            WorkflowEvent.actor_user_id == actor.id,
            WorkflowEvent.action.in_(ACTIONS),
        )
    )
    if date_from:
        events = events.where(
            WorkflowEvent.created_at >= datetime.combine(date_from, time.min, UTC)
        )
    if date_to:
        events = events.where(WorkflowEvent.created_at <= datetime.combine(date_to, time.max, UTC))
    if action:
        events = events.where(WorkflowEvent.action == action)

    rows = events.subquery().c
    visible = or_(rows.can_open, rows.can_summarize)
    query = select(
        rows.id,
        rows.created_at,
        rows.action,
        rows.correspondence_type,
        case((rows.can_open, rows.correspondence_id)).label("correspondence_id"),
        case((visible, rows.reference)).label("reference"),
        case((visible, rows.status)).label("status"),
        case((visible, rows.destination)).label("destination"),
    )
    if reference:
        query = query.where(visible, rows.reference.icontains(reference, autoescape=True))
    if destination:
        query = query.where(visible, rows.destination.icontains(destination, autoescape=True))
    return query.order_by(rows.created_at.desc(), rows.id.desc()).offset(offset).limit(limit)
