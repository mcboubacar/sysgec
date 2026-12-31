import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Assignment,
    AssignmentKind,
    AssignmentPurpose,
    AssignmentStatus,
    Correspondence,
    IncomingStatus,
    Notification,
    Role,
    RoleCode,
    User,
    UserRoleScope,
)


async def notify_user(
    session: AsyncSession,
    recipient_user_id: uuid.UUID,
    notification_type: str,
    title: str,
    message: str,
    correspondence_id: uuid.UUID | None = None,
    dedupe_key: str | None = None,
) -> Notification:
    notification = Notification(
        recipient_user_id=recipient_user_id,
        correspondence_id=correspondence_id,
        notification_type=notification_type,
        title=title,
        message=message,
        dedupe_key=dedupe_key,
    )
    session.add(notification)
    return notification


async def users_for_roles(
    session: AsyncSession,
    roles: set[RoleCode],
    unit_id: uuid.UUID | None = None,
) -> list[User]:
    query = (
        select(User)
        .join(UserRoleScope, UserRoleScope.user_id == User.id)
        .join(Role, Role.id == UserRoleScope.role_id)
        .where(User.is_active, User.keycloak_enabled, Role.code.in_(roles))
    )
    if unit_id:
        query = query.where(UserRoleScope.organizational_unit_id == unit_id)
    return list((await session.scalars(query)).unique().all())


async def responsible_recipients(
    session: AsyncSession, correspondence: Correspondence
) -> list[uuid.UUID]:
    unit_id = correspondence.responsible_unit_id
    if unit_id is None:
        return []
    assignees = set(
        await session.scalars(
            select(Assignment.assigned_user_id).where(
                Assignment.correspondence_id == correspondence.id,
                Assignment.organizational_unit_id == unit_id,
                Assignment.kind == AssignmentKind.RESPONSIBLE,
                Assignment.status == AssignmentStatus.ACTIVE,
                Assignment.purpose == AssignmentPurpose.ACTION,
            )
        )
    )
    if not assignees:
        return []
    users = await users_for_roles(session, {RoleCode.UNIT_MANAGER, RoleCode.CASE_OFFICER}, unit_id)
    return [
        user.id
        for user in users
        if user.organizational_unit_id == unit_id and (None in assignees or user.id in assignees)
    ]


TERMINAL_STATUSES = {
    IncomingStatus.CLOSED,
    IncomingStatus.CLOSED_WITH_REPLY,
    IncomingStatus.CLOSED_WITHOUT_REPLY,
    IncomingStatus.CANCELLED,
}


def is_overdue(correspondence: Correspondence, now: datetime | None = None) -> bool:
    if correspondence.status in TERMINAL_STATUSES or correspondence.archive_status != "ACTIVE":
        return False
    now = now or datetime.now(UTC)
    if correspondence.due_at and correspondence.due_at.tzinfo is None:
        now = now.replace(tzinfo=None)
    return bool(
        correspondence.due_at and correspondence.due_at < now and correspondence.closed_at is None
    )
