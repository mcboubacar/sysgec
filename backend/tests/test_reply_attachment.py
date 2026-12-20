from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    Correspondence,
    CorrespondenceType,
    DocumentVersion,
    DocumentVersionKind,
    IncomingStatus,
    OutgoingDetails,
)
from app.schemas import UserContext
from app.security import current_user


@pytest.mark.asyncio
async def test_attach_registered_reply_requires_role_scope_and_current_version(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Demande initiale",
            "received_at": datetime.now(UTC).isoformat(),
            "sender": {"name": "Administration partenaire"},
        },
    )
    assert incoming.status_code == 201
    incoming_id = UUID(incoming.json()["id"])
    units = await client.get("/api/v1/organization/units")
    unit_id = UUID(units.json()[0]["id"])
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        item = await session.get(Correspondence, incoming_id)
        assert item is not None
        item.status = IncomingStatus.PENDING_REPLY
        item.responsible_unit_id = unit_id
        for index, origin in enumerate(("REPLY", "SPONTANEOUS"), start=1):
            number = f"DEP-2026-{index:06d}"
            outgoing = Correspondence(
                reference=number,
                subject="Courrier officiel",
                type=CorrespondenceType.OUTGOING,
                status=IncomingStatus.REGISTERED,
                created_by=item.created_by,
            )
            session.add(outgoing)
            await session.flush()
            if origin == "REPLY":
                outgoing_id = outgoing.id
                session.add(
                    DocumentVersion(
                        correspondence_id=outgoing.id,
                        version_number=1,
                        kind=DocumentVersionKind.SIGNED,
                        is_locked=True,
                    )
                )
            session.add(
                OutgoingDetails(
                    correspondence_id=outgoing.id, origin=origin, official_number=number
                )
            )
        await session.commit()

    url = f"/api/v1/correspondences/{incoming_id}"
    payload = {"expected_row_version": 1, "official_number": "DEP-2026-000001"}
    assert (await client.post(f"{url}/attach-reply", json=payload)).status_code == 403

    async def unscoped_officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"])

    app.dependency_overrides[current_user] = unscoped_officer
    assert (await client.post(f"{url}/attach-reply", json=payload)).status_code == 403

    async def responsible_officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = responsible_officer
    missing = await client.post(
        f"{url}/attach-reply", json={**payload, "official_number": "DEP-2026-000002"}
    )
    assert missing.status_code == 404
    stale = await client.post(f"{url}/attach-reply", json={**payload, "expected_row_version": 2})
    assert stale.status_code == 409

    assert (await client.post(f"{url}/attach-reply", json=payload)).status_code == 204
    assert (await client.post(f"{url}/attach-reply", json=payload)).status_code == 204
    detail = await client.get(url)
    assert detail.json()["linked_reply_numbers"] == ["DEP-2026-000001"]
    assert detail.json()["row_version"] == 2
    assert detail.json()["status"] == "PENDING_REPLY"

    close_url = f"{url}/close-with-reply"
    close_payload = {**payload, "expected_row_version": 2}
    refused = await client.post(close_url, json=close_payload)
    assert refused.status_code == 409

    app.dependency_overrides[current_user] = unscoped_officer
    assert (await client.post(close_url, json=close_payload)).status_code == 403

    async def mail_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE"])

    app.dependency_overrides[current_user] = mail_office
    dispatched = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/dispatch",
        json={
            "expected_row_version": 1,
            "proof_reference": "DEMO-EXP-001",
            "dispatched_at": datetime.now(UTC).isoformat(),
        },
    )
    assert dispatched.status_code == 200
    assert dispatched.json()["status"] == "DISPATCHED"
    app.dependency_overrides[current_user] = responsible_officer
    closed = await client.post(close_url, json=close_payload)
    assert closed.status_code == 204
    assert (await client.get(url)).json()["status"] == "CLOSED_WITH_REPLY"

    app.dependency_overrides[current_user] = mail_office
    outgoing_closed = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/close", json={"expected_row_version": 2}
    )
    assert outgoing_closed.status_code == 200
    for archive_id in (incoming_id, outgoing_id):
        archived = await client.post(
            f"/api/v1/correspondences/{archive_id}/archive", json={"retention_rule": "Démo"}
        )
        assert archived.status_code == 200
    listed = await client.get("/api/v1/archive")
    assert listed.status_code == 200
    records = {row["correspondence_id"]: row for row in listed.json()}
    assert records[str(incoming_id)]["links"][0]["reference"] == "DEP-2026-000001"
    assert records[str(outgoing_id)]["links"][0]["reference"] == incoming.json()["reference"]

    async def archive_reader():
        return UserContext(subject="subject-1", roles=["ARCHIVE_READER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = archive_reader
    scoped = await client.get("/api/v1/archive")
    assert scoped.status_code == 200
    assert [row["correspondence_id"] for row in scoped.json()] == [str(incoming_id)]
    assert scoped.json()[0]["links"] == []
