import csv
import io
from contextlib import asynccontextmanager

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    Assignment,
    AssignmentKind,
    AssignmentStatus,
    ConfidentialityLevel,
    Contact,
    Correspondence,
    CorrespondenceLink,
    CorrespondenceParty,
    CorrespondenceType,
    DocumentVersion,
    DocumentVersionKind,
    IncomingDetails,
    IncomingStatus,
    OrganizationalUnit,
    OutgoingDetails,
    OutgoingOrigin,
    Priority,
    User,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select


@pytest.mark.asyncio
async def test_unit_view_requires_treatment_role(client):
    assert (await client.get("/api/v1/incoming", params={"vue": "entite"})).status_code == 403


@pytest.mark.asyncio
async def test_personal_registers_follow_routing_replies_and_authorship(client):
    received = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Dossier arrivé",
            "received_at": "2026-12-21T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert received.status_code == 201
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        unit_id = actor.organizational_unit_id
        peer = User(
            oidc_subject="peer",
            email="peer@example.test",
            display_name="Collègue",
            organizational_unit_id=unit_id,
        )
        other_unit = OrganizationalUnit(code="EXT", name="Autre unité")
        sender = Contact(name="Expéditeur fictif")
        session.add_all([peer, other_unit, sender])
        await session.flush()
        template = await session.scalar(select(IncomingDetails))
        incoming = {
            name: Correspondence(
                type=CorrespondenceType.INCOMING,
                reference=name,
                subject=name,
                status=IncomingStatus.CLOSED if name == "CLOTURE" else IncomingStatus.ASSIGNED,
                priority=Priority.HIGH
                if name in {"INDIVIDUEL", "COLLEGUE", "CLOTURE"}
                else Priority.NORMAL,
                confidentiality=ConfidentialityLevel.RESTRICTED
                if name == "RESTREINT"
                else ConfidentialityLevel.NORMAL,
            )
            for name in (
                "INDIVIDUEL",
                "UNITE",
                "COLLEGUE",
                "COPIE",
                "CLOTURE",
                "RETIRE",
                "RESTREINT",
            )
        }
        outgoing_targets = {
            "REPONSE": "INDIVIDUEL",
            "MA-REPONSE": "UNITE",
            "AUTRE-REPONSE": "COLLEGUE",
            "REPONSE-RESTREINTE": "RESTREINT",
        }
        outgoing = {
            name: Correspondence(
                type=CorrespondenceType.OUTGOING,
                reference=name,
                subject=name,
                status=IncomingStatus.PENDING_APPROVAL
                if name == "A-APPROUVER"
                else IncomingStatus.DRAFT,
                created_by=actor.id if name in {"INITIE", "MA-REPONSE"} else peer.id,
                responsible_unit_id=unit_id,
            )
            for name in (*outgoing_targets, "INITIE", "AUTRE-PROJET", "A-APPROUVER")
        }
        session.add_all([*incoming.values(), *outgoing.values()])
        await session.flush()
        for name, item in incoming.items():
            destination = other_unit.id if name == "COPIE" else unit_id
            item.responsible_unit_id = destination
            person_id = {"INDIVIDUEL": actor.id, "COLLEGUE": peer.id}.get(name)
            session.add_all(
                [
                    IncomingDetails(correspondence_id=item.id, received_at=template.received_at),
                    CorrespondenceParty(
                        correspondence_id=item.id, contact_id=sender.id, role="SENDER"
                    ),
                    Assignment(
                        correspondence_id=item.id,
                        organizational_unit_id=unit_id,
                        assigned_user_id=person_id,
                        kind=AssignmentKind.COPY if name == "COPIE" else AssignmentKind.RESPONSIBLE,
                        status={
                            "CLOTURE": AssignmentStatus.COMPLETED,
                            "RETIRE": AssignmentStatus.ENDED,
                        }.get(name, AssignmentStatus.ACTIVE),
                    ),
                ]
            )
        for name, item in outgoing.items():
            session.add_all(
                [
                    OutgoingDetails(
                        correspondence_id=item.id,
                        origin=OutgoingOrigin.REPLY
                        if name in outgoing_targets
                        else OutgoingOrigin.SPONTANEOUS,
                    ),
                    DocumentVersion(
                        correspondence_id=item.id,
                        version_number=1,
                        kind=DocumentVersionKind.DRAFT,
                        content_text="Projet de test",
                    ),
                ]
            )
            if name in outgoing_targets:
                session.add(
                    CorrespondenceLink(
                        source_id=item.id,
                        target_id=incoming[outgoing_targets[name]].id,
                        relation="REPLY_TO",
                    )
                )
        incoming_ids = {name: item.id for name, item in incoming.items()}
        outgoing_ids = {name: item.id for name, item in outgoing.items()}
        await session.commit()

    async def officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = officer
    result = await client.get("/api/v1/incoming")
    assert result.status_code == 200
    assert {item["reference"] for item in result.json()} == {
        "INDIVIDUEL",
        "UNITE",
        "COPIE",
        "CLOTURE",
    }
    unit_view = await client.get("/api/v1/incoming", params={"vue": "entite"})
    assert unit_view.status_code == 200
    assert {item["reference"] for item in unit_view.json()} == {
        "INDIVIDUEL", "UNITE", "CLOTURE"
    }

    async def manager():
        return UserContext(subject="subject-1", roles=["UNIT_MANAGER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = manager
    manager_view = await client.get("/api/v1/incoming", params={"vue": "entite"})
    assert manager_view.status_code == 200
    assert "COLLEGUE" not in {item["reference"] for item in manager_view.json()}
    assert (
        await client.get(f"/api/v1/correspondences/{incoming_ids['COLLEGUE']}")
    ).status_code == 403
    app.dependency_overrides[current_user] = officer

    assert (
        await client.get("/api/v1/incoming", params={"offset": 1, "limit": 2})
    ).json() == result.json()[1:3]
    assert (
        await client.get(f"/api/v1/correspondences/{incoming_ids['COLLEGUE']}")
    ).status_code == 403
    filtered = await client.get("/api/v1/incoming?etat=ASSIGNED&priority=HIGH&limit=1")
    assert filtered.status_code == 200
    assert [item["reference"] for item in filtered.json()] == ["INDIVIDUEL"]
    assert (await client.get("/api/v1/incoming?etat=ASSIGNED&priority=HIGH&offset=1")).json() == []
    assert (await client.get("/api/v1/incoming?priority=INVALID")).status_code == 422
    statuses = {item["reference"]: item["status"] for item in result.json()}
    assert statuses["CLOTURE"] == "CLOSED"
    assert statuses["INDIVIDUEL"] == "ASSIGNED"
    for name in ("INDIVIDUEL", "UNITE", "COPIE", "CLOTURE"):
        detail = await client.get(f"/api/v1/correspondences/{incoming_ids[name]}")
        assert detail.status_code == 200
        assert detail.json()["can_handle"] is (name in {"INDIVIDUEL", "UNITE"})
    start = await client.post(
        f"/api/v1/correspondences/{incoming_ids['INDIVIDUEL']}/start",
        json={"expected_row_version": 1},
    )
    assert start.status_code == 200
    updated = (await client.get("/api/v1/incoming")).json()
    assert (
        next(row["status"] for row in updated if row["reference"] == "INDIVIDUEL") == "IN_PROGRESS"
    )
    result = await client.get("/api/v1/outgoing")
    assert result.status_code == 200
    assert {item["reference"] for item in result.json()} == {"INITIE", "MA-REPONSE"}
    assert (
        await client.get(f"/api/v1/correspondences/{outgoing_ids['REPONSE']}/history")
    ).status_code == 403
    filtered = await client.get("/api/v1/outgoing?etat=DRAFT&origin=REPLY&limit=1")
    assert filtered.status_code == 200
    assert [item["reference"] for item in filtered.json()] == ["MA-REPONSE"]
    assert (await client.get("/api/v1/outgoing?etat=DRAFT&origin=REPLY&offset=1")).json() == []
    assert (await client.get("/api/v1/outgoing?etat=SIGNED&origin=REPLY")).json() == []
    assert (await client.get("/api/v1/outgoing?origin=INVALID")).status_code == 422
    targeted = await client.get(
        "/api/v1/outgoing", params={"correspondence_id": outgoing_ids["REPONSE"]}
    )
    assert targeted.status_code == 403
    search = await client.get("/api/v1/search", params={"q": "REPONSE"})
    assert [row["reference"] for row in search.json()] == ["MA-REPONSE"]
    report = await client.get("/api/v1/reports/correspondences/export")
    assert report.status_code == 200
    exported = csv.DictReader(io.StringIO(report.text))
    assert {row["reference"] for row in exported if row["type"] == "OUTGOING"} == {
        "INITIE",
        "MA-REPONSE",
    }
    assert (await client.get("/api/v1/outgoing?offset=1&limit=1")).json() == result.json()[1:2]
    assert (
        await client.get(
            "/api/v1/outgoing", params={"correspondence_id": outgoing_ids["AUTRE-REPONSE"]}
        )
    ).status_code == 403

    async def colleague():
        return UserContext(subject="peer", roles=["UNIT_MANAGER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = colleague
    assert {row["reference"] for row in (await client.get("/api/v1/incoming")).json()} == {
        "COLLEGUE",
        "UNITE",
        "COPIE",
        "CLOTURE",
    }
    colleague_unit_view = await client.get("/api/v1/incoming", params={"vue": "entite"})
    assert {row["reference"] for row in colleague_unit_view.json()} == {
        "COLLEGUE", "UNITE", "CLOTURE"
    }
    assert {row["reference"] for row in (await client.get("/api/v1/outgoing")).json()} == {
        "REPONSE",
        "AUTRE-REPONSE",
        "REPONSE-RESTREINTE",
        "AUTRE-PROJET",
        "A-APPROUVER",
    }

    async def approver():
        return UserContext(subject="subject-1", roles=["APPROVER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = approver
    result = await client.get("/api/v1/outgoing")
    assert {item["reference"] for item in result.json()} == {"INITIE", "MA-REPONSE"}
    action = await client.get(
        "/api/v1/outgoing", params={"correspondence_id": outgoing_ids["A-APPROUVER"]}
    )
    assert [item["reference"] for item in action.json()] == ["A-APPROUVER"]
    assert (
        await client.get(f"/api/v1/correspondences/{outgoing_ids['REPONSE']}/history")
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/correspondences/{outgoing_ids['A-APPROUVER']}/history")
    ).status_code == 200
    focused = await client.get(
        "/api/v1/outgoing",
        params={
            "correspondence_id": outgoing_ids["A-APPROUVER"],
            "etat": "DRAFT",
            "origin": "REPLY",
        },
    )
    assert focused.status_code == 200
    assert [item["reference"] for item in focused.json()] == ["A-APPROUVER"]
