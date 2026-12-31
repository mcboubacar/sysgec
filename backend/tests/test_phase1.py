import json
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from hashlib import sha256

import pytest
from app.db import get_session
from app.document_services import get_storage
from app.models import (
    ArchiveRecord,
    AuditLog,
    Base,
    Document,
    DocumentSecurityStatus,
    DocumentVersion,
    OcrStatus,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from signed_sample import sample_pdf


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"

    ready = await client.get("/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready"}
    metrics = await client.get("/metrics")
    assert metrics.status_code == 200
    assert "sysgec_http_requests_total" in metrics.text


@pytest.mark.asyncio
async def test_me_requires_provisioned_user(client):
    response = await client.get("/api/v1/me")
    assert response.status_code == 200
    assert response.json()["email"] == "admin@example.test"


@pytest.mark.asyncio
async def test_functional_admin_can_create_and_list_units(client):
    create = await client.post(
        "/api/v1/organization/units", json={"name": "Direction générale", "code": "DG"}
    )
    assert create.status_code == 201
    assert create.json()["code"] == "DG"
    listed = await client.get("/api/v1/organization/units")
    assert listed.status_code == 200
    assert [unit["code"] for unit in listed.json()] == ["BC", "DG"]


@pytest.mark.asyncio
async def test_mail_office_can_register_and_read_incoming(client):
    from app.main import app

    async def cleared_mail_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE", "CLEARANCE_RESTRICTED"])

    app.dependency_overrides[current_user] = cleared_mail_office
    create = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Demande de collaboration",
            "summary": "Courrier reçu pour instruction.",
            "received_at": "2026-12-14T10:00:00Z",
            "external_reference": "EXT-42",
            "channel": "POSTAL",
            "priority": "HIGH",
            "confidentiality": "RESTRICTED",
            "sender": {"name": "Institution partenaire", "organization": "Partenaire"},
            "recipients": [{"name": "Direction générale", "organization": "SYSGEC"}],
        },
    )
    assert create.status_code == 201
    body = create.json()
    assert body["reference"] == f"ARR-{datetime.now(UTC).year}-000001"
    assert body["status"] == "REGISTERED"
    assert body["sender"]["contact"]["name"] == "Institution partenaire"
    listed = await client.get("/api/v1/incoming")
    assert listed.status_code == 200
    assert [entry["id"] for entry in listed.json()] == [body["id"]]
    detail = await client.get(f"/api/v1/correspondences/{body['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_routing_requires_archived_scan(client):
    from app.main import app

    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Scan obligatoire",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )

    async def mail_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE"])

    app.dependency_overrides[current_user] = mail_office
    response = await client.post(
        f"/api/v1/correspondences/{incoming.json()['id']}/submit-routing",
        json={"expected_row_version": 1},
    )
    assert response.status_code == 409
    assert "scan" in response.json()["detail"]


@pytest.mark.asyncio
async def test_mail_office_needs_clearance_to_transmit_sensitive_incoming(client):
    from app.main import app

    async def cleared_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE", "CLEARANCE_RESTRICTED"])

    app.dependency_overrides[current_user] = cleared_office
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Transmission réservée",
            "received_at": "2026-12-14T10:00:00Z",
            "confidentiality": "RESTRICTED",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    identifier = incoming.json()["id"]
    document = await client.post(
        f"/api/v1/correspondences/{identifier}/documents",
        files={"file": ("scan.pdf", sample_pdf(), "application/pdf")},
    )
    assert document.status_code == 201
    archived = await client.post(
        f"/api/v1/incoming/{identifier}/scan-archive",
        json={"document_id": document.json()["id"]},
    )
    assert archived.status_code == 200

    async def uncleared_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE"])

    app.dependency_overrides[current_user] = uncleared_office
    url = f"/api/v1/correspondences/{identifier}/submit-routing"
    payload = {"expected_row_version": archived.json()["row_version"]}
    assert (await client.post(url, json=payload)).status_code == 403
    app.dependency_overrides[current_user] = cleared_office
    assert (await client.post(url, json=payload)).status_code == 200


@pytest.mark.asyncio
async def test_organization_is_limited_to_five_levels(client):
    parent_id = None
    for index in range(1, 6):
        response = await client.post(
            "/api/v1/organization/units",
            json={"name": f"Niveau {index}", "code": f"LVL{index}", "parent_id": parent_id},
        )
        assert response.status_code == 201
        assert response.json()["level"] == index
        parent_id = response.json()["id"]
    rejected = await client.post(
        "/api/v1/organization/units",
        json={"name": "Niveau 6", "code": "LVL6", "parent_id": parent_id},
    )
    assert rejected.status_code == 400


@pytest.mark.asyncio
async def test_technical_admin_does_not_get_business_read_access(client):
    async def system_admin():
        return UserContext(subject="subject-1", email="admin@example.test", roles=["SYSTEM_ADMIN"])

    from app.main import app

    app.dependency_overrides[current_user] = system_admin
    response = await client.get("/api/v1/incoming")
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_routing_assignment_processing_and_motivated_closure(client):
    from app.main import app

    office = app.dependency_overrides[current_user]
    pdf = sample_pdf()
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Courrier à ventiler",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    unit = await client.post(
        "/api/v1/organization/units", json={"name": "Direction technique", "code": "DT"}
    )
    correspondence = incoming.json()
    unit_id = unit.json()["id"]
    scanned = await client.post(
        f"/api/v1/correspondences/{correspondence['id']}/documents",
        files={"file": ("courrier.pdf", pdf, "application/pdf")},
    )
    assert scanned.status_code == 201
    archived_scan = await client.post(
        f"/api/v1/incoming/{correspondence['id']}/scan-archive",
        json={"document_id": scanned.json()["id"]},
    )
    assert archived_scan.status_code == 200

    async def routing_authority():
        return UserContext(subject="subject-1", roles=["ROUTING_AUTHORITY"])

    app.dependency_overrides[current_user] = routing_authority
    denied = await client.post(
        f"/api/v1/correspondences/{correspondence['id']}/submit-routing",
        json={"expected_row_version": 1},
    )
    assert denied.status_code == 403
    app.dependency_overrides[current_user] = office
    submitted = await client.post(
        f"/api/v1/correspondences/{correspondence['id']}/submit-routing",
        json={"expected_row_version": 1},
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "PENDING_ROUTING"
    app.dependency_overrides[current_user] = routing_authority
    path = f"/api/v1/correspondences/{correspondence['id']}"
    copy = {"expected_row_version": 2, "organizational_unit_id": unit_id, "purpose": "INFORMATION"}
    assert (await client.post(path + "/assign", json=copy)).status_code == 422
    assert (await client.post(path + "/assign-copy", json=copy)).status_code == 201
    assert (await client.post(path + "/assign-copy", json=copy)).status_code == 409
    pending = (await client.get(path)).json()
    assert (pending["status"], pending["row_version"]) == ("PENDING_ROUTING", 2)
    assert (await client.get("/api/v1/tasks/me")).json()[0]["kind"] == "ROUTING"
    assigned = await client.post(
        f"/api/v1/correspondences/{correspondence['id']}/assign",
        json={"expected_row_version": 2, "organizational_unit_id": unit_id},
    )
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "ASSIGNED"

    async def unit_manager():
        return UserContext(subject="subject-1", roles=["UNIT_MANAGER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = unit_manager
    tasks = await client.get("/api/v1/tasks/me")
    assert tasks.status_code == 200
    [task] = tasks.json()
    assert task["correspondence_id"] == correspondence["id"]
    assert task["kind"] == "RESPONSIBLE"
    assert task["status"] == "ASSIGNED"
    started = await client.post(
        f"/api/v1/correspondences/{correspondence['id']}/start",
        json={"expected_row_version": 3},
    )
    assert started.status_code == 200
    detail = await client.get(f"/api/v1/correspondences/{correspondence['id']}")
    assert detail.status_code == 200
    instruction = await client.post(
        f"/api/v1/correspondences/{correspondence['id']}/instructions",
        json={"text": "Analyser le courrier et proposer une suite."},
    )
    assert instruction.status_code == 201
    for reason in ["", "   ", "\t\n\u00a0"]:
        invalid = await client.post(
            path + "/close-without-reply", json={"expected_row_version": 4, "reason": reason}
        )
        assert invalid.status_code == 422
    unchanged = (await client.get(path)).json()
    assert (unchanged["status"], unchanged["row_version"], unchanged["closure_reason"]) == (
        "IN_PROGRESS",
        4,
        None,
    )
    closed = await client.post(
        f"/api/v1/correspondences/{correspondence['id']}/close-without-reply",
        json={
            "expected_row_version": 4,
            "reason": "  Information seulement, aucune réponse requise.  ",
        },
    )
    assert closed.status_code == 200
    assert closed.json()["closure_reason"] == "Information seulement, aucune réponse requise."
    assert closed.json()["status"] == "CLOSED_WITHOUT_REPLY"
    assert (await client.get("/api/v1/tasks/me")).json() == []

    history_url = f"/api/v1/correspondences/{correspondence['id']}/history"
    history = await client.get(history_url)
    assert history.status_code == 200
    events = history.json()
    assert any(
        event["previous_status"] == "IN_PROGRESS" and event["new_status"] == "CLOSED_WITHOUT_REPLY"
        for event in events
    )
    assert events == sorted(events, key=lambda event: (event["created_at"], event["id"]))
    second = await client.get(history_url, params={"offset": 1, "limit": 1})
    assert second.status_code == 200
    assert second.json() == events[1:2]
    assert (await client.get(history_url, params={"limit": 101})).status_code == 422

    async def other_unit_manager():
        return UserContext(subject="subject-1", roles=["UNIT_MANAGER"], unit_ids=[uuid.uuid4()])

    app.dependency_overrides[current_user] = other_unit_manager
    assert (await client.get(history_url)).status_code == 403
    app.dependency_overrides[current_user] = office
    storage = app.dependency_overrides[get_storage]()
    [key] = storage.objects
    original = storage.objects.pop(key)
    data = {"retention_rule": "10 ans"}
    assert (await client.post(path + "/archive", json=data)).status_code == 503
    storage.objects[key] = (b"x" * len(pdf), "application/pdf")
    assert (await client.post(path + "/archive", json=data)).status_code == 409
    storage.objects[key] = original
    assert (await client.post(path + "/archive", json=data)).status_code == 200
    [archive] = (await client.get("/api/v1/archive")).json()
    assert archive["final_document_id"] == scanned.json()["id"]
    result = await client.get(f"/api/v1/archive/{correspondence['id']}/document")
    assert result.status_code == 200
    assert sha256(result.content).hexdigest() == scanned.json()["sha256"]
    assert result.content == pdf


@pytest.mark.asyncio
async def test_stale_transition_is_rejected(client):
    from app.main import app

    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Version concurrente",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "A"},
        },
    )
    scanned = await client.post(
        f"/api/v1/correspondences/{incoming.json()['id']}/documents",
        files={"file": ("courrier.pdf", b"%PDF-1.4\n", "application/pdf")},
    )
    await client.post(
        f"/api/v1/incoming/{incoming.json()['id']}/scan-archive",
        json={"document_id": scanned.json()["id"]},
    )

    async def mail_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE"])

    app.dependency_overrides[current_user] = mail_office
    first = await client.post(
        f"/api/v1/correspondences/{incoming.json()['id']}/submit-routing",
        json={"expected_row_version": 1},
    )
    stale = await client.post(
        f"/api/v1/correspondences/{incoming.json()['id']}/submit-routing",
        json={"expected_row_version": 1},
    )
    assert first.status_code == 200
    assert stale.status_code == 409


@pytest.mark.asyncio
async def test_outgoing_full_workflow_with_return_and_locked_signature(client):
    from app.main import app

    created = await client.post(
        "/api/v1/outgoing",
        json={
            "subject": "Réponse officielle",
            "origin": "SPONTANEOUS",
            "draft_text": "Version initiale de la réponse.",
            "recipients": [{"name": "Administration partenaire"}],
        },
    )
    assert created.status_code == 201
    outgoing = created.json()
    outgoing_id = outgoing["id"]

    submitted = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/submit",
        json={"expected_row_version": 1},
    )
    assert submitted.status_code == 200

    async def approver():
        return UserContext(subject="subject-1", roles=["APPROVER"])

    app.dependency_overrides[current_user] = approver
    rejected = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/reject",
        json={"expected_row_version": 2, "comment": "Préciser la base juridique."},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "RETURNED"
    notifications = await client.get("/api/v1/notifications", params={"unread_only": True})
    assert notifications.status_code == 200
    assert notifications.json()[0]["notification_type"] == "RETURNED_FOR_CORRECTION"
    notification_id = notifications.json()[0]["id"]
    marked = await client.post(f"/api/v1/notifications/{notification_id}/read")
    assert marked.status_code == 200
    assert marked.json()["read_at"] is not None

    async def writer():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE"])

    app.dependency_overrides[current_user] = writer
    revised = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/versions",
        json={
            "content_text": "Version corrigée de la réponse.",
            "expected_row_version": rejected.json()["row_version"],
        },
    )
    assert revised.status_code == 201
    assert revised.json()["current_version_number"] == 2
    assert revised.json()["row_version"] == 4
    resubmitted = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/submit",
        json={"expected_row_version": revised.json()["row_version"]},
    )
    assert resubmitted.status_code == 200

    app.dependency_overrides[current_user] = approver
    approved = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/approve",
        json={"expected_row_version": resubmitted.json()["row_version"]},
    )
    assert approved.status_code == 200
    requested = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/request-signature",
        json={"expected_row_version": approved.json()["row_version"]},
    )
    assert requested.status_code == 200
    assert (await client.get("/api/v1/outgoing?signature_only=true")).status_code == 403

    app.dependency_overrides[current_user] = writer
    newer_draft = await client.post(
        "/api/v1/outgoing",
        json={
            "subject": "Projet à préparer",
            "origin": "SPONTANEOUS",
            "draft_text": "Projet indépendant de la signature.",
            "recipients": [{"name": "Destinataire fictif"}],
        },
    )
    assert newer_draft.status_code == 201

    async def signatory():
        return UserContext(subject="subject-1", roles=["SIGNATORY"])

    app.dependency_overrides[current_user] = signatory
    queue = await client.get("/api/v1/outgoing?signature_only=true&limit=1")
    assert queue.status_code == 200
    [pending] = queue.json()
    assert pending["id"] == outgoing_id
    assert pending["status"] == "PENDING_SIGNATURE"
    assert (await client.get("/api/v1/outgoing?signature_only=true&offset=1")).json() == []
    signed_pdf = sample_pdf()
    scan = await client.post(
        f"/api/v1/correspondences/{outgoing_id}/documents",
        files={"file": ("signe.pdf", signed_pdf, "application/pdf")},
    )
    assert scan.status_code == 201
    signed = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/sign",
        json={
            "expected_row_version": pending["row_version"],
            "document_id": scan.json()["id"],
        },
    )
    assert signed.status_code == 200
    assert signed.json()["status"] == "SIGNED"
    assert signed.json()["current_version_locked"] is True
    assert (await client.get("/api/v1/outgoing?signature_only=true")).json() == []

    app.dependency_overrides[current_user] = writer

    async def versions():
        async with asynccontextmanager(app.dependency_overrides[get_session])() as db:
            return (
                await db.execute(
                    select(
                        DocumentVersion.id,
                        DocumentVersion.is_locked,
                        DocumentVersion.document_id,
                        Document.sha256,
                    )
                    .outerjoin(Document, Document.id == DocumentVersion.document_id)
                    .order_by(DocumentVersion.version_number)
                )
            ).all()

    before = await versions()
    denied = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/versions",
        json={
            "expected_row_version": signed.json()["row_version"],
            "content_text": "Texte exclu du journal",
        },
    )
    assert denied.status_code == 409 and before == await versions()
    assert before[-1][1:] == (True, uuid.UUID(scan.json()["id"]), sha256(signed_pdf).hexdigest())
    async with asynccontextmanager(app.dependency_overrides[get_session])() as db:
        [entry] = (
            await db.scalars(select(AuditLog).filter_by(action="LOCKED_VERSION_CHANGE_DENIED"))
        ).all()
        assert entry.actor_user_id and entry.created_at and entry.resource_id == outgoing_id
        assert json.loads(entry.metadata_json) == {
            "version_id": str(before[-1][0]),
            "reason": "LOCKED_VERSION",
        }
    registered = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/register",
        json={"expected_row_version": signed.json()["row_version"]},
    )
    assert registered.status_code == 200
    assert registered.json()["official_number"] == f"DEP-{datetime.now(UTC).year}-000001"
    dispatched = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/dispatch",
        json={
            "expected_row_version": registered.json()["row_version"],
            "proof_reference": "dispatch-proof-1",
            "dispatched_at": "2026-12-14T12:00:00Z",
        },
    )
    assert dispatched.status_code == 200
    closed = await client.post(
        f"/api/v1/outgoing/{outgoing_id}/close",
        json={"expected_row_version": dispatched.json()["row_version"]},
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "CLOSED"

    archived = await client.post(
        f"/api/v1/correspondences/{outgoing_id}/archive",
        json={"retention_rule": "10 ans", "physical_location": "MAG-01"},
    )
    assert archived.status_code == 200
    assert archived.json()["correspondence_id"] == outgoing_id

    listed = await client.get("/api/v1/archive")
    assert listed.status_code == 200
    assert listed.json()[0]["correspondence_id"] == outgoing_id
    assert listed.json()[0]["final_document_id"] == scan.json()["id"]
    final_document = await client.get(f"/api/v1/archive/{outgoing_id}/document")
    assert final_document.status_code == 200
    assert final_document.content == signed_pdf

    async def functional_admin():
        return UserContext(subject="subject-1", roles=["FUNCTIONAL_ADMIN"])

    app.dependency_overrides[current_user] = functional_admin
    path = f"/api/v1/correspondences/{outgoing_id}/archive"
    assert (await client.post(path + "/reopen", json={"reason": "  \n"})).status_code == 422
    reasons = ["Contrôle complémentaire demandé par la direction.", "Vérification finale"]
    for reason in reasons:
        app.dependency_overrides[current_user] = functional_admin
        payload = {"reason": "  " + reason + "  "}
        reopened = await client.post(path + "/reopen", json=payload)
        assert reopened.status_code == 200 and reopened.json()["reopened_reason"] == reason
        assert (await client.post(path + "/reopen", json=payload)).status_code == 409
        app.dependency_overrides[current_user] = writer
        tasks = (await client.get("/api/v1/tasks/me")).json()
        [task] = [t for t in tasks if t["correspondence_id"] == outgoing_id]
        assert task["kind"] == "ARCHIVAL" and task["correspondence_id"] == outgoing_id
        rule = {"retention_rule": "10 ans"}
        replace = await client.post(path, json={**rule, "final_document_id": str(uuid.uuid4())})
        assert replace.status_code == 409
        again = await client.post(path, json=rule)
        assert again.status_code == 200 and again.json()["reopened_at"] is None
        assert again.json()["physical_location"] == "MAG-01"
        assert (await client.post(path, json=rule)).status_code == 409
        assert (await client.get(f"/api/v1/archive/{outgoing_id}/document")).content == signed_pdf
    async with asynccontextmanager(app.dependency_overrides[get_session])() as db:
        [record] = (await db.scalars(select(ArchiveRecord))).all()
        assert str(record.final_document_id) == scan.json()["id"]
        logs = await db.scalars(
            select(AuditLog.metadata_json).filter_by(action="CORRESPONDENCE_ARCHIVED")
        )
        assert sorted(json.loads(meta)["reopened_reason"] for meta in logs if meta) == sorted(
            reasons
        )


@pytest.mark.asyncio
async def test_document_upload_search_and_download(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Contrat de coopération",
            "summary": "Pièce jointe à conserver.",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Partenaire"},
        },
    )
    assert incoming.status_code == 201
    correspondence_id = incoming.json()["id"]
    uploaded = await client.post(
        f"/api/v1/correspondences/{correspondence_id}/documents",
        files={"file": ("contrat.pdf", b"%PDF-1.4\n", "application/pdf")},
    )
    assert uploaded.status_code == 201
    document = uploaded.json()
    assert document["security_status"] == "CLEAN"
    assert document["ocr_status"] == "QUEUED"

    downloaded = await client.get(f"/api/v1/documents/{document['id']}/download")
    assert downloaded.status_code == 200
    assert downloaded.json()["url"].startswith("memory://")

    search = await client.get("/api/v1/search", params={"q": "Contrat"})
    assert search.status_code == 200
    assert search.json()[0]["correspondence_id"] == correspondence_id

    rejected = await client.post(
        f"/api/v1/correspondences/{correspondence_id}/documents",
        files={"file": ("contrat.exe", b"MZ", "application/octet-stream")},
    )
    assert rejected.status_code == 415


@pytest.mark.asyncio
async def test_dashboard_and_controlled_exports(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Indicateur de suivi",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Partenaire"},
        },
    )
    assert incoming.status_code == 201

    dashboard = await client.get("/api/v1/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["received"] == 1
    assert dashboard.json()["sent"] == 0

    csv_export = await client.get(
        "/api/v1/reports/correspondences/export", params={"format": "csv"}
    )
    assert csv_export.status_code == 200
    assert "reference,type,subject" in csv_export.text

    xlsx_export = await client.get(
        "/api/v1/reports/correspondences/export", params={"format": "xlsx"}
    )
    assert xlsx_export.status_code == 200
    assert xlsx_export.content[:2] == b"PK"


def test_ocr_failure_can_be_retried_without_losing_document(tmp_path, monkeypatch):
    import app.worker as worker

    database_path = tmp_path / "resilience.db"
    engine = create_engine(f"sqlite:///{database_path}")
    Base.metadata.create_all(engine)
    document = Document(
        correspondence_id="00000000-0000-0000-0000-000000000001",
        original_filename="scan.pdf",
        mime_type="application/pdf",
        size_bytes=5,
        sha256="a" * 64,
        storage_key="documents/scan.pdf",
        security_status=DocumentSecurityStatus.CLEAN,
        ocr_status=OcrStatus.QUEUED,
    )
    with Session(engine) as session:
        session.add(document)
        session.commit()
        document_id = str(document.id)

    monkeypatch.setattr(worker.settings, "database_url", f"sqlite:///{database_path}")

    class Storage:
        def get(self, _key):
            return b"%PDF"

    def failing_extract(*_args):
        raise ValueError("Document illisible")

    monkeypatch.setattr(worker, "get_storage", lambda: Storage())
    monkeypatch.setattr(worker, "extract_text", failing_extract)
    assert worker.process_document_ocr.run(document_id) == "FAILED"

    assert worker.process_document_ocr.run(document_id) == "skipped"
    with Session(engine) as session:
        stored = session.get(Document, document_id)
        stored.ocr_status = OcrStatus.QUEUED
        stored.ocr_attempts = 0
        session.commit()
    monkeypatch.setattr(worker, "extract_text", lambda *args: "Texte récupéré")
    assert worker.process_document_ocr.run(document_id) == "COMPLETED"
    with Session(engine) as session:
        stored = session.scalar(select(Document).where(Document.id == document_id))
        assert stored is not None
        assert stored.ocr_status == OcrStatus.COMPLETED
        assert stored.extracted_text == "Texte récupéré"


@pytest.mark.asyncio
async def test_metrics_group_document_paths_without_identifiers(client):
    missing = uuid.uuid4()
    response = await client.get(f"/api/v1/documents/{missing}/download")
    assert response.status_code == 404
    metrics = (await client.get("/metrics")).text
    assert 'path="/api/v1/documents/{document_id}/download"' in metrics
    assert str(missing) not in metrics
