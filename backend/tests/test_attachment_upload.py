import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import pytest
from app.db import get_session
from app.main import app
from app.models import AuditLog, Correspondence, Document, IncomingStatus, User
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import func, select


@pytest.mark.asyncio
async def test_incoming_attachment_requires_active_state_and_authorized_role(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Courrier avec annexe",
            "received_at": datetime.now(UTC).isoformat(),
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    identifier = incoming.json()["id"]
    path = f"/api/v1/correspondences/{identifier}/attachments"
    file = {"file": ("annexe.pdf", b"%PDF-1.4\n", "application/pdf")}
    added = await client.post(path, files=file)
    assert added.status_code == 201
    assert added.json()["security_status"] == "CLEAN"
    assert (await client.get(f"/api/v1/documents/{added.json()['id']}/content")).status_code == 200

    async def routing_authority():
        return UserContext(subject="subject-1", roles=["ROUTING_AUTHORITY"])

    office = app.dependency_overrides[current_user]
    app.dependency_overrides[current_user] = routing_authority
    assert (await client.post(path, files=file)).status_code == 403
    app.dependency_overrides[current_user] = office

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        correspondence = await session.get(Correspondence, uuid.UUID(identifier))
        correspondence.status = IncomingStatus.CLOSED_WITHOUT_REPLY
        await session.commit()
    assert (await client.post(path, files=file)).status_code == 409
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        assert await session.scalar(
            select(func.count(Document.id)).where(
                Document.correspondence_id == uuid.UUID(identifier)
            )
        ) == 1
        events = await session.scalars(
            select(AuditLog.action).where(AuditLog.resource_id == identifier)
        )
        assert {"ATTACHMENT_UPLOAD_DENIED", "ATTACHMENT_UPLOAD_REJECTED"} <= set(events)


@pytest.mark.asyncio
async def test_outgoing_attachment_is_limited_to_author_draft(client):
    outgoing = await client.post(
        "/api/v1/outgoing",
        json={
            "subject": "Départ avec annexe",
            "origin": "SPONTANEOUS",
            "recipients": [{"name": "Destinataire"}],
            "draft_text": "Projet.",
        },
    )
    assert outgoing.status_code == 201
    identifier = outgoing.json()["id"]
    path = f"/api/v1/correspondences/{identifier}/attachments"
    file = {"file": ("annexe.pdf", b"%PDF-1.4\n", "application/pdf")}
    assert (await client.post(path, files=file)).status_code == 201

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        author = await session.get(User, uuid.UUID(outgoing.json()["created_by"]))
        unit_id = author.organizational_unit_id
        session.add(
            User(
                oidc_subject="colleague",
                email="colleague@example.test",
                display_name="Collègue",
                organizational_unit_id=unit_id,
            )
        )
        await session.commit()

    async def colleague():
        return UserContext(subject="colleague", roles=["CASE_OFFICER"], unit_ids=[unit_id])

    author_context = app.dependency_overrides[current_user]
    app.dependency_overrides[current_user] = colleague
    assert (await client.post(path, files=file)).status_code == 403
    app.dependency_overrides[current_user] = author_context

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        correspondence = await session.get(Correspondence, uuid.UUID(identifier))
        correspondence.status = IncomingStatus.PENDING_APPROVAL
        await session.commit()
    assert (await client.post(path, files=file)).status_code == 409
