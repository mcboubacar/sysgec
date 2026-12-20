import pytest
from app.main import app
from app.schemas import UserContext
from app.security import current_user


@pytest.mark.asyncio
async def test_unit_scope_cannot_read_correspondence_assigned_elsewhere(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Courrier cloisonné",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    unit_a = await client.post(
        "/api/v1/organization/units",
        json={"name": "Unité A", "code": "UA"},
    )
    unit_b = await client.post(
        "/api/v1/organization/units",
        json={"name": "Unité B", "code": "UB"},
    )
    assert incoming.status_code == 201
    assert unit_a.status_code == 201
    assert unit_b.status_code == 201
    document = await client.post(
        f"/api/v1/correspondences/{incoming.json()['id']}/documents",
        files={"file": ("courrier.pdf", b"%PDF-1.4\n", "application/pdf")},
    )
    await client.post(
        f"/api/v1/incoming/{incoming.json()['id']}/scan-archive",
        json={"document_id": document.json()["id"]},
    )

    async def routing_authority():
        return UserContext(subject="subject-1", roles=["ROUTING_AUTHORITY"])

    app.dependency_overrides[current_user] = routing_authority
    correspondence_id = incoming.json()["id"]
    submitted = await client.post(
        f"/api/v1/correspondences/{correspondence_id}/submit-routing",
        json={"expected_row_version": 1},
    )
    assigned = await client.post(
        f"/api/v1/correspondences/{correspondence_id}/assign",
        json={"expected_row_version": 2, "organizational_unit_id": unit_a.json()["id"]},
    )
    assert submitted.status_code == 200
    assert assigned.status_code == 200

    async def unrelated_unit_manager():
        return UserContext(
            subject="subject-1", roles=["UNIT_MANAGER"], unit_ids=[unit_b.json()["id"]]
        )

    app.dependency_overrides[current_user] = unrelated_unit_manager
    forbidden = await client.get(f"/api/v1/correspondences/{correspondence_id}")
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_quarantined_document_cannot_be_downloaded(client, monkeypatch):
    from app import main

    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Document suspect",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    monkeypatch.setattr(
        main.ClamAVScanner,
        "scan",
        lambda _scanner, _content: (False, "Signature de test détectée"),
    )
    uploaded = await client.post(
        f"/api/v1/correspondences/{incoming.json()['id']}/documents",
        files={"file": ("suspect.pdf", b"%PDF-1.4\n", "application/pdf")},
    )
    assert uploaded.status_code == 201
    document = uploaded.json()
    assert document["security_status"] == "QUARANTINED"
    downloaded = await client.get(f"/api/v1/documents/{document['id']}/download")
    assert downloaded.status_code == 423


@pytest.mark.asyncio
async def test_binary_signature_mismatch_is_rejected(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Format invalide",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    rejected = await client.post(
        f"/api/v1/correspondences/{incoming.json()['id']}/documents",
        files={"file": ("faux.pdf", b"not-a-pdf", "application/pdf")},
    )
    assert rejected.status_code == 415
    assert "signature" in rejected.json()["detail"].lower()


@pytest.mark.asyncio
async def test_concurrent_assignment_version_is_rejected(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Affectation concurrente",
            "received_at": "2026-12-14T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    unit = await client.post(
        "/api/v1/organization/units", json={"name": "Unité concurrence", "code": "UC"}
    )
    assert incoming.status_code == 201
    assert unit.status_code == 201
    document = await client.post(
        f"/api/v1/correspondences/{incoming.json()['id']}/documents",
        files={"file": ("courrier.pdf", b"%PDF-1.4\n", "application/pdf")},
    )
    await client.post(
        f"/api/v1/incoming/{incoming.json()['id']}/scan-archive",
        json={"document_id": document.json()["id"]},
    )

    async def routing_authority():
        return UserContext(subject="subject-1", roles=["ROUTING_AUTHORITY"])

    app.dependency_overrides[current_user] = routing_authority
    correspondence_id = incoming.json()["id"]
    submitted = await client.post(
        f"/api/v1/correspondences/{correspondence_id}/submit-routing",
        json={"expected_row_version": 1},
    )
    first = await client.post(
        f"/api/v1/correspondences/{correspondence_id}/assign",
        json={"expected_row_version": 2, "organizational_unit_id": unit.json()["id"]},
    )
    second = await client.post(
        f"/api/v1/correspondences/{correspondence_id}/assign",
        json={"expected_row_version": 2, "organizational_unit_id": unit.json()["id"]},
    )
    assert submitted.status_code == 200
    assert first.status_code == 200
    assert second.status_code == 409
