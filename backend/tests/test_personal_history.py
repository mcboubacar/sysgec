from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    Assignment,
    AssignmentStatus,
    AuditLog,
    ConfidentialityLevel,
    Correspondence,
    CorrespondenceType,
    IncomingStatus,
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

pytestmark = pytest.mark.asyncio
PATH = "/api/v1/tasks/me/history"


def db():
    return asynccontextmanager(app.dependency_overrides[get_session])()


def identify(role, unit=None, subject="subject-1"):
    async def identity():
        return UserContext(subject=subject, roles=[role], unit_ids=[unit] if unit else [])

    app.dependency_overrides[current_user] = identity


async def register(client):
    response = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Contenu privé à exclure",
            "received_at": "2026-04-10T09:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert response.status_code == 201
    return UUID(response.json()["id"])


async def test_assignment_destination_is_frozen_and_actor_scoped(client):
    identifier = await register(client)
    url = f"/api/v1/correspondences/{identifier}"
    async with db() as session:
        unit = OrganizationalUnit(code="DT", name="Direction technique")
        session.add(unit)
        await session.flush()
        recipient = User(
            oidc_subject="agent",
            email="agent@example.test",
            display_name="Agent A",
            organizational_unit_id=unit.id,
        )
        role = Role(code=RoleCode.CASE_OFFICER, name="Agent de traitement")
        session.add_all([recipient, role])
        await session.flush()
        session.add(
            UserRoleScope(
                user_id=recipient.id,
                role_id=role.id,
                organizational_unit_id=unit.id,
            )
        )
        item = await session.get(Correspondence, identifier)
        item.status = IncomingStatus.PENDING_ROUTING
        await session.commit()
    identify("ROUTING_AUTHORITY")
    body = {
        "organizational_unit_id": str(unit.id),
        "assigned_user_id": str(recipient.id),
        "expected_row_version": 1,
    }
    assert (await client.post(url + "/assign", json=body)).status_code == 200
    assert (await client.post(url + "/assign", json=body)).status_code == 409
    async with db() as session:
        (await session.get(OrganizationalUnit, unit.id)).name = "Nouveau nom"
        (await session.get(User, recipient.id)).display_name = "Autre nom"
        await session.commit()
    response = await client.get(PATH, params={"action": "ASSIGNED", "destination": "technique"})
    assert response.status_code == 200
    [row] = response.json()
    assert row["destination"] == "Direction technique (DT) · Agent A"
    assert row["correspondence_id"] == str(identifier)
    assert row["status"] == "ASSIGNED"
    assert "Contenu privé" not in response.text
    identify("CASE_OFFICER", unit.id, "agent")
    assert (await client.get(PATH)).json() == []
    assert (await client.post(url + "/start", json={"expected_row_version": 2})).status_code == 200
    [started] = (await client.get(PATH)).json()
    assert started["destination"] == "Nouveau nom (DT)"
    assert started["action"] == "STARTED"
    assert (await client.get(PATH, params={"actor_user_id": str(uuid4())})).json() == [started]
    async with db() as session:
        assignment = await session.scalar(select(Assignment))
        assignment.status = AssignmentStatus.ENDED
        await session.commit()
    [redacted] = (await client.get(PATH)).json()
    for field in ("correspondence_id", "reference", "destination", "status"):
        assert redacted[field] is None
    for params in ({"reference": started["reference"]}, {"destination": "DT"}):
        assert (await client.get(PATH, params=params)).json() == []
    assert (await client.get(url)).status_code == 403


async def test_history_filters_days_pagination_and_literal_wildcards(client):
    identifier = await register(client)
    base = datetime(2026, 4, 10, tzinfo=UTC)
    async with db() as session:
        actor = await session.scalar(select(User))
        for minutes in [-1, *range(22), 1439, 1440]:
            session.add(
                WorkflowEvent(
                    correspondence_id=identifier,
                    actor_user_id=actor.id,
                    action="INSTRUCTION_ADDED",
                    destination="Guichet 100%_DAF",
                    created_at=base + timedelta(minutes=minutes),
                )
            )
        session.add(
            WorkflowEvent(
                correspondence_id=identifier,
                actor_user_id=actor.id,
                action="INSTRUCTION_ADDED",
                destination="Guichet 100xYDAF",
                created_at=base,
            )
        )
        await session.commit()
    filters = {
        "reference": "arr-",
        "action": "INSTRUCTION_ADDED",
        "destination": "%_daf",
        "date_from": "2026-04-10",
        "date_to": "2026-04-10",
    }
    first = (await client.get(PATH, params={**filters, "limit": 20})).json()
    second = (await client.get(PATH, params={**filters, "limit": 20, "offset": 20})).json()
    assert (len(first), len(second)) == (20, 3)
    all_rows = first + second
    assert len({row["id"] for row in all_rows}) == 23
    assert all_rows == sorted(
        all_rows, key=lambda row: (row["created_at"], row["id"]), reverse=True
    )
    assert all_rows[0]["created_at"].startswith("2026-04-10T23:59")
    assert all_rows[-1]["created_at"].startswith("2026-04-10T00:00")
    for params in (
        {"limit": 101},
        {"offset": -1},
        {"action": "AUTHENTICATED"},
        {"date_from": "2026-04-11", "date_to": "2026-04-10"},
        {"date_from": "invalid"},
        {"reference": "x" * 101},
        {"destination": "x" * 301},
    ):
        assert (await client.get(PATH, params=params)).status_code == 422


async def test_completed_role_task_has_no_link_and_confidential_rows_are_masked(client):
    async with db() as session:
        actor = await session.scalar(select(User))
        item = Correspondence(
            type=CorrespondenceType.OUTGOING,
            status=IncomingStatus.CLOSED,
            reference="DEP-2026-000023",
            subject="Non diffusé",
            archive_status="ARCHIVED",
        )
        session.add(item)
        await session.flush()
        session.add(
            WorkflowEvent(
                correspondence_id=item.id, actor_user_id=actor.id, action="SIGNATURE_REQUESTED"
            )
        )
        await session.commit()
    identify("APPROVER")
    [row] = (await client.get(PATH)).json()
    assert (row["destination"], row["status"]) == ("Signataire", "ARCHIVED")
    assert row["reference"] == item.reference
    assert row["correspondence_id"] is None
    assert (await client.get(f"/api/v1/outgoing?correspondence_id={item.id}")).status_code == 403
    identify("SIGNATORY")
    assert (await client.get(PATH)).json()[0]["reference"] is None
    identify("APPROVER")
    async with db() as session:
        (
            await session.get(Correspondence, item.id)
        ).confidentiality = ConfidentialityLevel.CONFIDENTIAL
        await session.commit()
    result = await client.get(PATH)
    assert item.reference not in result.text
    assert (await client.get(PATH, params={"destination": "Signataire"})).json() == []


async def test_archive_and_dispatch_recorded_without_read_audit_noise(client):
    created = await client.post(
        "/api/v1/outgoing",
        json={
            "subject": "Expédition",
            "draft_text": "Brouillon",
            "recipients": [
                {"name": "Service achats", "organization": "Commune"},
                {"name": "Agence régionale", "email": "private@example.test"},
            ],
            "copies": [{"name": "Autre destinataire"}],
        },
    )
    identifier = UUID(created.json()["id"])
    async with db() as session:
        item = await session.get(Correspondence, identifier)
        item.status = IncomingStatus.REGISTERED
        await session.commit()
    url = f"/api/v1/outgoing/{identifier}"
    dispatch = await client.post(
        url + "/dispatch",
        json={
            "expected_row_version": 1,
            "proof_reference": "PREUVE",
            "dispatched_at": "2026-01-01T12:00:00Z",
        },
    )
    assert dispatch.status_code == 200
    assert (await client.post(url + "/close", json={"expected_row_version": 2})).status_code == 200
    archive = await client.post(
        f"/api/v1/correspondences/{identifier}/archive", json={"retention_rule": "Recette"}
    )
    assert archive.status_code == 200
    rows = (await client.get(PATH)).json()
    assert len(rows) == 4
    assert (await client.get(PATH)).json() == rows
    by_action = {r["action"]: r for r in rows}
    assert by_action["CORRESPONDENCE_ARCHIVED"]["destination"] == "Archives"
    assert by_action["DISPATCHED"]["destination"] == "Agence régionale · Service achats (Commune)"
    assert all(r["status"] == "ARCHIVED" for r in rows)
    async with db() as session:
        assert await session.scalar(select(AuditLog.id).filter_by(action="MY_HISTORY_READ"))


@pytest.mark.parametrize("role", ["SYSTEM_ADMIN", "ARCHIVE_READER", "AUDITOR", "CASE_OFFICER"])
async def test_history_requires_current_task_entitlement_and_audits_denial(client, role):
    identify(role)
    assert (await client.get(PATH)).status_code == 403
    async with db() as session:
        assert await session.scalar(select(AuditLog.id).filter_by(action="MY_HISTORY_DENIED"))
