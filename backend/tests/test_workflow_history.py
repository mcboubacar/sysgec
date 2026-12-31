import uuid
from datetime import UTC, datetime, timedelta

import pytest
from app.db import get_session
from app.main import app
from app.models import AuditLog, Correspondence, User, WorkflowEvent
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select


@pytest.mark.asyncio
async def test_history_checks_confidentiality_and_records_denial(client):
    async def cleared_mail_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE", "CLEARANCE_CONFIDENTIAL"])

    app.dependency_overrides[current_user] = cleared_mail_office
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Courrier confidentiel",
            "received_at": "2026-12-14T10:00:00Z",
            "confidentiality": "CONFIDENTIAL",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    correspondence_id = incoming.json()["id"]
    url = f"/api/v1/correspondences/{correspondence_id}/history"
    actor_id = (await client.get("/api/v1/me")).json()["user_id"]
    allowed = await client.get(url)
    assert allowed.status_code == 200
    [event] = allowed.json()
    assert event["actor_user_id"] == actor_id
    assert event["previous_status"] is None
    assert event["new_status"] == "REGISTERED"
    assert event["action"] == "REGISTERED"

    async for session in app.dependency_overrides[get_session]():
        actor = await session.get(User, uuid.UUID(actor_id))
        unit_id = actor.organizational_unit_id
        correspondence = await session.get(Correspondence, uuid.UUID(correspondence_id))
        correspondence.responsible_unit_id = unit_id
        await session.commit()

    async def scoped_reader():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = scoped_reader
    assert (await client.get(url)).status_code == 403

    async for session in app.dependency_overrides[get_session]():
        entries = await session.scalars(
            select(AuditLog).where(
                AuditLog.actor_user_id == uuid.UUID(actor_id),
                AuditLog.resource_id == correspondence_id,
            )
        )
        assert {"WORKFLOW_HISTORY_READ", "WORKFLOW_HISTORY_DENIED"} <= {
            entry.action for entry in entries
        }


@pytest.mark.asyncio
async def test_outgoing_history_requires_business_authorization(client):
    outgoing = await client.post(
        "/api/v1/outgoing",
        json={
            "subject": "Courrier spontané",
            "origin": "SPONTANEOUS",
            "recipients": [{"name": "Destinataire"}],
            "draft_text": "Projet de lettre.",
        },
    )
    assert outgoing.status_code == 201
    url = f"/api/v1/correspondences/{outgoing.json()['id']}/history"

    async def approver():
        return UserContext(subject="subject-1", roles=["APPROVER"])

    app.dependency_overrides[current_user] = approver
    history = await client.get(url)
    assert history.status_code == 200
    assert [event["new_status"] for event in history.json()] == ["DRAFT"]

    async def system_admin():
        return UserContext(subject="subject-1", roles=["SYSTEM_ADMIN"])

    app.dependency_overrides[current_user] = system_admin
    assert (await client.get(url)).status_code == 403
    assert (await client.get(f"/api/v1/correspondences/{uuid.uuid4()}/history")).status_code == 404


@pytest.mark.asyncio
async def test_history_shows_receiving_unit_and_omits_technical_events(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Parcours de ventilation",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    identifier = incoming.json()["id"]
    keywords = await client.put(
        f"/api/v1/correspondences/{identifier}/keywords",
        json={"expected_row_version": incoming.json()["row_version"], "keywords": ["recette"]},
    )
    assert keywords.status_code == 200
    uploaded = await client.post(
        f"/api/v1/correspondences/{identifier}/documents",
        files={"file": ("scan.pdf", b"%PDF-1.4\n", "application/pdf")},
    )
    assert uploaded.status_code == 201
    archived = await client.post(
        f"/api/v1/incoming/{identifier}/scan-archive",
        json={"document_id": uploaded.json()["id"]},
    )
    assert archived.status_code == 200

    async def routing_authority():
        return UserContext(subject="subject-1", roles=["ROUTING_AUTHORITY"])

    routed = await client.post(
        f"/api/v1/correspondences/{identifier}/submit-routing",
        json={"expected_row_version": archived.json()["row_version"]},
    )
    assert routed.status_code == 200
    app.dependency_overrides[current_user] = routing_authority
    actor_unit_id = (await client.get("/api/v1/me")).json()["organizational_unit_id"]
    assigned = await client.post(
        f"/api/v1/correspondences/{identifier}/assign",
        json={
            "expected_row_version": routed.json()["row_version"],
            "organizational_unit_id": actor_unit_id,
        },
    )
    assert assigned.status_code == 200
    async for session in app.dependency_overrides[get_session]():
        recorded = await session.scalars(
            select(WorkflowEvent).where(WorkflowEvent.correspondence_id == uuid.UUID(identifier))
        )
        event_times = {
            "REGISTERED": 0,
            "SUBMITTED_FOR_ROUTING": 2,
            "ASSIGNED": 3,
        }
        for event in recorded:
            if event.action in event_times:
                event.created_at = datetime(2026, 12, 14, tzinfo=UTC) + timedelta(
                    minutes=event_times[event.action]
                )
        session.add_all(
            WorkflowEvent(
                correspondence_id=uuid.UUID(identifier),
                action=action,
                created_at=datetime(2026, 12, 14, 0, 1, tzinfo=UTC),
            )
            for action in (
                "DEMO_REGISTERED",
                "DEMO_SCAN_REPAIRED",
                "DEMO_FALSE_SIGNATURE_CORRECTED",
            )
        )
        await session.commit()
    url = f"/api/v1/correspondences/{identifier}/history"
    history = await client.get(url)
    assert history.status_code == 200
    assert [event["action"] for event in history.json()] == [
        "REGISTERED", "SUBMITTED_FOR_ROUTING", "ASSIGNED"
    ]
    assert history.json()[1]["destination"] == "Autorité de ventilation"
    assert history.json()[2]["destination"] == "Bureau courrier (BC)"
    second_page = await client.get(url, params={"offset": 1, "limit": 1})
    assert [event["action"] for event in second_page.json()] == ["SUBMITTED_FOR_ROUTING"]
