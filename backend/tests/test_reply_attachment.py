from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    Assignment,
    AssignmentKind,
    AuditLog,
    Correspondence,
    CorrespondenceLink,
    CorrespondenceType,
    Dispatch,
    DocumentVersion,
    DocumentVersionKind,
    IncomingStatus,
    OutgoingDetails,
    User,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select


@pytest.mark.asyncio
async def test_create_reply_requires_responsible_assignment_and_links_draft(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Courrier à traiter",
            "received_at": datetime.now(UTC).isoformat(),
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    incoming_id = UUID(incoming.json()["id"])
    url = f"/api/v1/correspondences/{incoming_id}"
    unit_id = UUID((await client.get("/api/v1/me")).json()["organizational_unit_id"])
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        item = await session.get(Correspondence, incoming_id)
        item.responsible_unit_id = unit_id
        item.status = IncomingStatus.IN_PROGRESS
        assignment = Assignment(
            correspondence_id=incoming_id, organizational_unit_id=unit_id, kind=AssignmentKind.COPY
        )
        session.add(assignment)
        await session.flush()
        assignment_id = assignment.id
        await session.commit()
    payload = {
        "subject": "Réponse",
        "origin": "REPLY",
        "draft_text": "Projet de réponse",
        "recipients": [{"name": "Expéditeur"}],
        "reply_to_ids": [str(incoming_id)],
    }
    assert (await client.post("/api/v1/outgoing", json=payload)).status_code == 403

    async def officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = officer
    assert (await client.get(url)).json()["can_create_reply"] is False
    assert (await client.post("/api/v1/outgoing", json=payload)).status_code == 403
    invalid = await client.post("/api/v1/outgoing", json={**payload, "reply_to_ids": []})
    assert invalid.status_code == 422
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        assert list(await session.scalars(select(CorrespondenceLink))) == []
        assert list(await session.scalars(select(OutgoingDetails))) == []
        assignment = await session.get(Assignment, assignment_id)
        assignment.kind = AssignmentKind.RESPONSIBLE
        await session.commit()

    assert (await client.get(url)).json()["can_create_reply"] is True
    created = await client.post("/api/v1/outgoing", json=payload)
    assert created.status_code == 201
    assert created.json()["status"] == "DRAFT"
    assert created.json()["origin"] == "REPLY"
    source = (await client.get(url)).json()
    assert source["status"] == "PENDING_REPLY"
    assert source["row_version"] == 2
    history = (await client.get(f"{url}/history")).json()
    assert any(
        event["action"] == "REPLY_PREPARED"
        and event["previous_status"] == "IN_PROGRESS"
        and event["new_status"] == "PENDING_REPLY"
        for event in history
    )
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        [link] = list(await session.scalars(select(CorrespondenceLink)))
        assert (link.source_id, link.target_id, link.relation) == (
            UUID(created.json()["id"]),
            incoming_id,
            "REPLY_TO",
        )
        assert "OUTGOING_REPLY_DENIED" in set(await session.scalars(select(AuditLog.action)))
        item = await session.get(Correspondence, incoming_id)
        item.status = IncomingStatus.CLOSED_WITH_REPLY
        await session.commit()
    assert (await client.get(url)).json()["can_create_reply"] is False
    assert (await client.post("/api/v1/outgoing", json=payload)).status_code == 409


@pytest.mark.asyncio
async def test_submission_ends_incoming_work_and_return_only_reopens_draft(client):
    created = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "À traiter",
            "received_at": datetime.now(UTC).isoformat(),
            "sender": {"name": "Demandeur"},
        },
    )
    identifier = created.json()["id"]
    url = f"/api/v1/correspondences/{identifier}"
    unit = UUID((await client.get("/api/v1/me")).json()["organizational_unit_id"])
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        incoming = await session.get(Correspondence, UUID(identifier))
        incoming.status = IncomingStatus.IN_PROGRESS
        incoming.responsible_unit_id = unit
        session.add(
            Assignment(
                correspondence_id=incoming.id,
                organizational_unit_id=unit,
                kind=AssignmentKind.RESPONSIBLE,
            )
        )
        await session.commit()

    async def officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit])

    async def approver():
        return UserContext(subject="subject-1", roles=["APPROVER"])

    app.dependency_overrides[current_user] = officer
    payload = {
        "subject": "Réponse",
        "origin": "REPLY",
        "draft_text": "Projet à valider",
        "recipients": [{"name": "Demandeur"}],
        "reply_to_ids": [identifier],
    }
    draft = (await client.post("/api/v1/outgoing", json=payload)).json()
    departure = f"/api/v1/outgoing/{draft['id']}"
    assert (await client.get(url)).json()["can_handle"] is True
    submitted = await client.post(f"{departure}/submit", json={"expected_row_version": 1})
    assert submitted.json()["status"] == "PENDING_APPROVAL"
    assert (await client.get("/api/v1/tasks/me")).json() == []
    detail = (await client.get(url)).json()
    assert detail["can_handle"] is detail["can_create_reply"] is False
    assert detail["can_read_contributions"] is True
    assert detail["closing_reply_numbers"] == []
    assert (await client.get("/api/v1/outgoing")).json()[0]["id"] == draft["id"]
    assert (await client.post("/api/v1/outgoing", json=payload)).status_code == 403
    assert (await client.post(f"{url}/instructions", json={"text": "Test"})).status_code == 403
    for target in (identifier, draft["id"]):
        result = await client.post(
            f"/api/v1/correspondences/{target}/documents",
            files={"file": ("piece.pdf", b"%PDF-1.4\n", "application/pdf")},
        )
        assert result.status_code == 403
    app.dependency_overrides[current_user] = approver
    rejected = await client.post(
        f"{departure}/reject", json={"expected_row_version": 2, "comment": "À corriger"}
    )
    assert rejected.json()["status"] == "RETURNED"
    app.dependency_overrides[current_user] = officer
    [task] = (await client.get("/api/v1/tasks/me")).json()
    assert (task["correspondence_id"], task["kind"]) == (draft["id"], "DRAFTING")
    assert (await client.get(url)).json()["can_handle"] is False
    assert (
        await client.post(f"{departure}/submit", json={"expected_row_version": 3})
    ).status_code == 200
    assert (await client.get("/api/v1/tasks/me")).json() == []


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
        session.add(
            Assignment(
                correspondence_id=item.id,
                organizational_unit_id=unit_id,
                kind=AssignmentKind.RESPONSIBLE,
            )
        )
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
    assert refused.status_code == 403
    assert detail.json()["closing_reply_numbers"] == []
    assert detail.json()["can_handle"] is False
    assert (await client.get("/api/v1/tasks/me")).json() == []

    app.dependency_overrides[current_user] = unscoped_officer
    assert (await client.post(close_url, json=close_payload)).status_code == 403

    async def mail_office():
        return UserContext(subject="clerk", roles=["MAIL_OFFICE"])

    async def routing():
        return UserContext(subject="clerk", roles=["ROUTING_AUTHORITY"])

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        session.add(
            User(
                oidc_subject="clerk",
                email="clerk@example.test",
                display_name="Bureau",
                organizational_unit_id=unit_id,
            )
        )
        await session.commit()

    async def incoming_tasks():
        tasks = (await client.get("/api/v1/tasks/me")).json()
        return [t["kind"] for t in tasks if t["correspondence_id"] == str(incoming_id)]

    app.dependency_overrides[current_user] = mail_office
    assert await incoming_tasks() == []
    assert (await client.get(url)).json()["closing_reply_numbers"] == []
    assert (await client.post(close_url, json=close_payload)).status_code == 409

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
    assert await incoming_tasks() == ["CLOSE_WITH_REPLY"]
    assert (await client.get(url)).json()["closing_reply_numbers"] == ["DEP-2026-000001"]
    assert (await client.get("/api/v1/outgoing")).json() == []
    assert (await client.post(close_url, json=payload)).status_code == 409
    wrong = {**close_payload, "official_number": "DEP-2026-000002"}
    assert (await client.post(close_url, json=wrong)).status_code == 409
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        proof = await session.scalar(select(Dispatch))
        proof.proof_reference = "   "
        await session.commit()
    assert await incoming_tasks() == []
    assert (await client.get(url)).json()["closing_reply_numbers"] == []
    assert (await client.post(close_url, json=close_payload)).status_code == 409
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        proof = await session.scalar(select(Dispatch))
        proof.proof_reference = "DEMO-EXP-001"
        await session.commit()

    # Une ventilation collective ne transfère pas les droits de l'auteur de la réponse.
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        session.add(
            User(
                oidc_subject="peer",
                email="peer@example.test",
                display_name="Collègue",
                organizational_unit_id=unit_id,
            )
        )
        await session.commit()

    async def colleague():
        return UserContext(subject="peer", roles=["UNIT_MANAGER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = colleague
    shared = await client.get(url)
    assert shared.status_code == 200
    assert shared.json()["can_handle"] is False
    assert shared.json()["linked_reply_numbers"] == []
    assert shared.json()["closing_reply_numbers"] == []
    assert await incoming_tasks() == []
    assert (await client.post(f"{url}/attach-reply", json=close_payload)).status_code == 404
    assert (await client.post(close_url, json=close_payload)).status_code == 403
    assert (await client.get(url)).json()["row_version"] == 2

    app.dependency_overrides[current_user] = responsible_officer
    assert (await client.post(close_url, json=close_payload)).status_code == 403
    assert (await client.get(url)).json()["closing_reply_numbers"] == []
    assert await incoming_tasks() == []

    async def author_with_both_roles():
        return UserContext(
            subject="subject-1", roles=["CASE_OFFICER", "MAIL_OFFICE"], unit_ids=[unit_id]
        )

    app.dependency_overrides[current_user] = author_with_both_roles
    assert await incoming_tasks() == []
    assert (await client.post(close_url, json=close_payload)).status_code == 409

    app.dependency_overrides[current_user] = mail_office
    outgoing_closed = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/close", json={"expected_row_version": 2}
    )
    assert outgoing_closed.status_code == 200
    app.dependency_overrides[current_user] = routing
    assert (await client.get("/api/v1/tasks/me")).json() == []
    assert (await client.get(url)).json()["closing_reply_numbers"] == []
    assert (await client.post(close_url, json=close_payload)).status_code == 403
    archive_outgoing = f"/api/v1/correspondences/{outgoing_id}/archive"
    refused = await client.post(archive_outgoing, json={"retention_rule": "Démo"})
    assert refused.status_code == 403
    app.dependency_overrides[current_user] = mail_office
    archived = await client.post(archive_outgoing, json={"retention_rule": "Démo"})
    assert archived.status_code == 200

    async def archive_reader():
        return UserContext(subject="subject-1", roles=["ARCHIVE_READER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = archive_reader
    assert (await client.post(close_url, json=close_payload)).status_code == 403
    app.dependency_overrides[current_user] = mail_office
    assert await incoming_tasks() == ["CLOSE_WITH_REPLY"]
    assert (await client.get(url)).json()["closing_reply_numbers"] == ["DEP-2026-000001"]
    assert (await client.post(close_url, json=close_payload)).status_code == 204
    assert (await client.get(url)).json()["status"] == "CLOSED_WITH_REPLY"
    assert await incoming_tasks() == ["ARCHIVAL"]
    app.dependency_overrides[current_user] = routing
    assert await incoming_tasks() == []
    assert (await client.post(f"{url}/archive", json={"retention_rule": "Démo"})).status_code == 403
    app.dependency_overrides[current_user] = mail_office
    assert (await client.post(close_url, json=close_payload)).status_code == 409
    assert (
        await client.post(
            f"{url}/archive",
            json={"retention_rule": "Démo", "missing_document_reason": "Reprise historique"},
        )
    ).status_code == 200
    assert await incoming_tasks() == []
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actions = set(await session.scalars(select(AuditLog.action)))
        assert {"CLOSE_WITH_REPLY_DENIED", "CLOSED_WITH_REPLY", "CLOSING_REPLY_USED"} <= actions
    listed = await client.get("/api/v1/archive")
    assert listed.status_code == 200
    records = {row["correspondence_id"]: row for row in listed.json()}
    assert records[str(incoming_id)]["links"][0]["reference"] == "DEP-2026-000001"
    assert records[str(outgoing_id)]["links"][0]["reference"] == incoming.json()["reference"]

    app.dependency_overrides[current_user] = archive_reader
    scoped = await client.get("/api/v1/archive")
    assert scoped.status_code == 200
    assert [row["correspondence_id"] for row in scoped.json()] == [str(incoming_id)]
    assert scoped.json()[0]["links"] == []
