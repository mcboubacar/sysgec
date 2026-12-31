import uuid
from contextlib import asynccontextmanager

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    Assignment,
    AssignmentStatus,
    AuditLog,
    Notification,
    OrganizationalUnit,
    Role,
    RoleCode,
    User,
    UserRoleScope,
    WorkflowEvent,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select


@pytest.mark.asyncio
@pytest.mark.parametrize("in_progress", [False, True])
async def test_reassignment_preserves_history_notifies_and_revokes_old_handler(
    client, in_progress
):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Dossier à réorienter",
            "received_at": "2026-12-21T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    identifier = incoming.json()["id"]
    scan = await client.post(
        f"/api/v1/correspondences/{identifier}/documents",
        files={"file": ("scan.pdf", b"%PDF-1.4\n", "application/pdf")},
    )
    assert scan.status_code == 201
    archived = await client.post(
        f"/api/v1/incoming/{identifier}/scan-archive",
        json={"document_id": scan.json()["id"]},
    )
    assert archived.status_code == 200

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        bureau = await session.scalar(
            select(OrganizationalUnit).where(OrganizationalUnit.code == "BC")
        )
        first_unit = OrganizationalUnit(name="Direction A", code="A", parent_id=bureau.id, level=2)
        next_unit = OrganizationalUnit(name="Direction B", code="B", parent_id=bureau.id, level=2)
        role = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        session.add_all([first_unit, next_unit, role])
        await session.flush()
        first_user = User(
            oidc_subject="first-handler",
            email="first@example.test",
            display_name="Premier agent",
            organizational_unit_id=first_unit.id,
        )
        next_user = User(
            oidc_subject="next-handler",
            email="next@example.test",
            display_name="Nouvel agent",
            organizational_unit_id=next_unit.id,
        )
        session.add_all([first_user, next_user])
        await session.flush()
        session.add_all(
            [
                UserRoleScope(
                    user_id=first_user.id, role_id=role.id, organizational_unit_id=first_unit.id
                ),
                UserRoleScope(
                    user_id=next_user.id, role_id=role.id, organizational_unit_id=next_unit.id
                ),
            ]
        )
        await session.commit()
        bureau_id, first_unit_id, next_unit_id = bureau.id, first_unit.id, next_unit.id
        first_user_id, next_user_id = first_user.id, next_user.id

    async def router():
        return UserContext(subject="subject-1", roles=["ROUTING_AUTHORITY"], unit_ids=[bureau_id])

    routed = await client.post(
        f"/api/v1/correspondences/{identifier}/submit-routing",
        json={"expected_row_version": archived.json()["row_version"]},
    )
    assert routed.status_code == 200
    app.dependency_overrides[current_user] = router
    assigned = await client.post(
        f"/api/v1/correspondences/{identifier}/assign",
        json={
            "expected_row_version": routed.json()["row_version"],
            "organizational_unit_id": str(first_unit_id),
            "assigned_user_id": str(first_user_id),
        },
    )
    assert assigned.status_code == 200
    current = assigned
    if in_progress:
        async def first_handler():
            return UserContext(
                subject="first-handler", roles=["CASE_OFFICER"], unit_ids=[first_unit_id]
            )

        app.dependency_overrides[current_user] = first_handler
        current = await client.post(
            f"/api/v1/correspondences/{identifier}/start",
            json={"expected_row_version": assigned.json()["row_version"]},
        )
        assert current.status_code == 200
        app.dependency_overrides[current_user] = router
    path = f"/api/v1/correspondences/{identifier}/reassign"
    command = {
        "expected_row_version": current.json()["row_version"],
        "organizational_unit_id": str(next_unit_id),
        "assigned_user_id": str(next_user_id),
    }
    moved = await client.post(path, json=command)
    assert moved.status_code == 200
    assert moved.json()["status"] == "ASSIGNED"
    assert moved.json()["responsible_unit_id"] == str(next_unit_id)
    assert (await client.post(path, json=command)).status_code == 409
    assert (
        await client.post(
            path, json={**command, "expected_row_version": moved.json()["row_version"]}
        )
    ).status_code == 409

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        assignments = list(
            await session.scalars(
                select(Assignment).where(Assignment.correspondence_id == uuid.UUID(identifier))
            )
        )
        assert len(assignments) == 2
        by_unit = {assignment.organizational_unit_id: assignment for assignment in assignments}
        assert by_unit[first_unit_id].status == AssignmentStatus.ENDED
        assert by_unit[first_unit_id].ended_at is not None
        assert by_unit[next_unit_id].status == AssignmentStatus.ACTIVE
        notifications = list(
            await session.scalars(
                select(Notification).where(Notification.correspondence_id == uuid.UUID(identifier))
            )
        )
        assert any(
            n.recipient_user_id == next_user_id and n.notification_type == "REASSIGNMENT"
            for n in notifications
        )
        ended = await session.scalar(
            select(Notification).where(
                Notification.recipient_user_id == first_user_id,
                Notification.notification_type == "ASSIGNMENT_ENDED",
            )
        )
        assert ended is not None and ended.correspondence_id is None
        assert "Dossier à réorienter" not in ended.message
        event = await session.scalar(
            select(WorkflowEvent).where(
                WorkflowEvent.correspondence_id == uuid.UUID(identifier),
                WorkflowEvent.action == "REASSIGNED",
            )
        )
        assert event.destination == "Direction B (B) · Nouvel agent"
        log = await session.scalar(
            select(AuditLog).where(
                AuditLog.resource_id == identifier,
                AuditLog.action == "REASSIGNMENT_RECORDED",
            )
        )
        assert str(by_unit[first_unit_id].id) in log.metadata_json
        assert str(by_unit[next_unit_id].id) in log.metadata_json

    async def old_handler():
        return UserContext(
            subject="first-handler", roles=["CASE_OFFICER"], unit_ids=[first_unit_id]
        )

    app.dependency_overrides[current_user] = old_handler
    assert (await client.get("/api/v1/tasks/me")).json() == []
    assert (
        await client.post(
            f"/api/v1/correspondences/{identifier}/start",
            json={"expected_row_version": moved.json()["row_version"]},
        )
    ).status_code == 403

    async def new_handler():
        return UserContext(subject="next-handler", roles=["CASE_OFFICER"], unit_ids=[next_unit_id])

    app.dependency_overrides[current_user] = new_handler
    tasks = await client.get("/api/v1/tasks/me")
    assert tasks.status_code == 200
    assert [task["correspondence_id"] for task in tasks.json()] == [identifier]
    assert (
        await client.post(
            f"/api/v1/correspondences/{identifier}/start",
            json={"expected_row_version": moved.json()["row_version"]},
        )
    ).status_code == 200
