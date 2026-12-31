from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import pytest
from app.db import get_session
from app.main import app
from app.models import AuditLog, ConfidentialityLevel, Correspondence, IncomingStatus
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import func, select

pytestmark = pytest.mark.asyncio


def incoming_payload(follow_up_to_id: str | None = None, level: str = "NORMAL") -> dict:
    return {
        "subject": "Courrier complémentaire",
        "received_at": "2026-12-30T11:00:00Z",
        "sender": {"name": "Organisation fictive"},
        "confidentiality": level,
        "follow_up_to_id": follow_up_to_id,
    }


async def test_follow_up_is_created_with_bidirectional_link_in_one_transaction(client):
    first = await client.post("/api/v1/incoming", json=incoming_payload())
    assert first.status_code == 201
    source = first.json()
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        count_before = await session.scalar(select(func.count(Correspondence.id)))

    open_target = await client.post("/api/v1/incoming", json=incoming_payload(source["id"]))
    assert open_target.status_code == 409
    missing_target = await client.post("/api/v1/incoming", json=incoming_payload(str(uuid4())))
    assert missing_target.status_code == 404
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        assert await session.scalar(select(func.count(Correspondence.id))) == count_before
        original = await session.get(Correspondence, UUID(source["id"]))
        original.status = IncomingStatus.CLOSED_WITHOUT_REPLY
        await session.commit()

    second = await client.post("/api/v1/incoming", json=incoming_payload(source["id"]))
    assert second.status_code == 201
    follow_up = second.json()
    assert follow_up["row_version"] == 2
    forward = await client.get(f"/api/v1/correspondences/{follow_up['id']}/links")
    reverse = await client.get(f"/api/v1/correspondences/{source['id']}/links")
    assert forward.status_code == reverse.status_code == 200
    assert forward.json()[0]["reference"] == source["reference"]
    assert forward.json()[0]["relation"] == "FOLLOW_UP_TO"
    assert reverse.json()[0]["reference"] == follow_up["reference"]
    assert reverse.json()[0]["direction"] == "target_to_source"
    original_after = await client.get(f"/api/v1/correspondences/{source['id']}")
    assert original_after.json()["status"] == "CLOSED_WITHOUT_REPLY"


async def test_follow_up_cannot_downgrade_confidentiality_or_bypass_clearance(client):
    first = await client.post("/api/v1/incoming", json=incoming_payload())
    assert first.status_code == 201
    source_id = first.json()["id"]
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        original = await session.get(Correspondence, UUID(source_id))
        original.status = IncomingStatus.CLOSED_WITHOUT_REPLY
        original.confidentiality = ConfidentialityLevel.RESTRICTED
        await session.commit()

    hidden = await client.post("/api/v1/incoming", json=incoming_payload(source_id))
    assert hidden.status_code == 404

    async def cleared_user():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE", "CLEARANCE_RESTRICTED"])

    app.dependency_overrides[current_user] = cleared_user
    lower = await client.post("/api/v1/incoming", json=incoming_payload(source_id))
    assert lower.status_code == 422
    valid = await client.post(
        "/api/v1/incoming", json=incoming_payload(source_id, "RESTRICTED")
    )
    assert valid.status_code == 201
    assert valid.json()["confidentiality"] == "RESTRICTED"
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actions = set(
            await session.scalars(
                select(AuditLog.action).where(AuditLog.resource_id == source_id)
            )
        )
    assert "FOLLOW_UP_CREATE_DENIED" in actions
    assert "FOLLOW_UP_CREATE_REJECTED" in actions
