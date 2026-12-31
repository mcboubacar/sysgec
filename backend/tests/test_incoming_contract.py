from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    Assignment,
    AssignmentKind,
    AssignmentPurpose,
    AssignmentStatus,
    AuditLog,
    ConfidentialityLevel,
    Correspondence,
    IncomingStatus,
    OrganizationalUnit,
    Priority,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select

pytestmark = pytest.mark.asyncio


def incoming():
    return {
        "subject": "Essai",
        "received_at": datetime.now(UTC).isoformat(),
        "sender": {"name": "Service"},
    }


@pytest.mark.parametrize("priority", list(Priority))
@pytest.mark.parametrize("level", list(ConfidentialityLevel))
async def test_entry_preserves_priority_and_confidentiality(client, priority, level):
    async def cleared_mail_office():
        return UserContext(
            subject="subject-1", roles=["MAIL_OFFICE", "CLEARANCE_HIGHLY_CONFIDENTIAL"]
        )

    app.dependency_overrides[current_user] = cleared_mail_office
    response = await client.post(
        "/api/v1/incoming", json={**incoming(), "priority": priority, "confidentiality": level}
    )
    assert response.status_code == 201
    item = await client.get("/api/v1/correspondences/" + response.json()["id"])
    assert item.status_code == 200
    assert (item.json()["priority"], item.json()["confidentiality"]) == (priority, level)


async def test_repair_information_requires_authority_and_preserves_single_owner(client):
    item = (await client.post("/api/v1/incoming", json=incoming())).json()
    cid = UUID(item["id"])
    path = f"/api/v1/correspondences/{cid}"
    session = asynccontextmanager(app.dependency_overrides[get_session])
    async with session() as db:
        unit = await db.scalar(select(OrganizationalUnit.id))
        other = OrganizationalUnit(code="OTHER", name="Autre unité")
        db.add(other)
        await db.flush()
        row = await db.get(Correspondence, cid)
        row.status = IncomingStatus.ASSIGNED
        row.responsible_unit_id = unit
        previous = Assignment(
            correspondence_id=cid,
            organizational_unit_id=unit,
            kind=AssignmentKind.RESPONSIBLE,
            purpose=AssignmentPurpose.INFORMATION,
        )
        db.add(previous)
        await db.commit()

    def identity(role, scope):
        async def current():
            return UserContext(subject="subject-1", roles=[role], unit_ids=[scope])

        app.dependency_overrides[current_user] = current

    payload = {"expected_row_version": 1, "organizational_unit_id": str(unit)}
    identity("CASE_OFFICER", unit)
    assert (await client.post(path + "/assign", json=payload)).status_code == 403
    identity("ROUTING_AUTHORITY", other.id)
    assert (
        await client.post(
            path + "/assign", json={**payload, "organizational_unit_id": str(other.id)}
        )
    ).status_code == 403
    identity("ROUTING_AUTHORITY", unit)
    assert (await client.get(path)).json()["needs_routing_repair"]
    assert (await client.get("/api/v1/tasks/me")).json()[0]["kind"] == "ROUTING"
    assert (await client.post(path + "/assign", json=payload)).status_code == 200
    assert not (await client.get(path)).json()["needs_routing_repair"]
    assert (await client.get("/api/v1/tasks/me")).json() == []
    assert (
        await client.post(path + "/assign", json={**payload, "expected_row_version": 2})
    ).status_code == 409
    async with session() as db:
        old = await db.get(Assignment, previous.id)
        assert old.ended_at and old.status == AssignmentStatus.ENDED
        [active] = (
            await db.scalars(select(Assignment).filter_by(status=AssignmentStatus.ACTIVE))
        ).all()
        assert (
            active.kind == AssignmentKind.RESPONSIBLE and active.purpose == AssignmentPurpose.ACTION
        )
        [repair] = (
            await db.scalars(select(AuditLog).filter_by(action="INFORMATION_ASSIGNMENT_REPAIRED"))
        ).all()
        assert repair.resource_id == str(cid) and str(old.id) in repair.metadata_json
    identity("CASE_OFFICER", unit)
    assert (await client.post(path + "/start", json={"expected_row_version": 2})).status_code == 200
