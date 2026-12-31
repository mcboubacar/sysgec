"""Protected reading of the original scan and the signed outgoing version."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime

import pytest
from app.db import get_session
from app.document_services import ClamAVScanner
from app.main import app
from app.models import OrganizationalUnit, User
from app.schemas import UserContext
from app.security import current_user

from test_transactional_workflow import make_signed


@pytest.mark.asyncio
async def test_incoming_scan_content_is_readable_and_private(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Scan à consulter",
            "received_at": datetime.now(UTC).isoformat(),
            "sender": {"name": "Expéditeur fictif"},
        },
    )
    assert incoming.status_code == 201
    identifier = incoming.json()["id"]
    pdf = b"%PDF-1.4\nscan de recette\n"
    uploaded = await client.post(
        f"/api/v1/correspondences/{identifier}/documents",
        files={"file": ("scan.pdf", pdf, "application/pdf")},
    )
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]
    archived = await client.post(
        f"/api/v1/incoming/{identifier}/scan-archive",
        json={"document_id": document_id},
    )
    assert archived.status_code == 200
    assert archived.json()["scan_document_id"] == document_id

    result = await client.get(f"/api/v1/documents/{document_id}/content")
    assert result.status_code == 200
    assert result.content == pdf
    assert result.headers["content-type"].startswith("application/pdf")
    assert result.headers["cache-control"] == "private, no-store"


@pytest.mark.asyncio
async def test_document_list_is_paginated_and_excludes_primary_scan(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Pièces à consulter",
            "received_at": datetime.now(UTC).isoformat(),
            "sender": {"name": "Expéditeur fictif"},
        },
    )
    assert incoming.status_code == 201
    identifier = incoming.json()["id"]
    documents = []
    for name in ("scan.pdf", "annexe.pdf"):
        uploaded = await client.post(
            f"/api/v1/correspondences/{identifier}/documents",
            files={"file": (name, b"%PDF-1.4\n", "application/pdf")},
        )
        assert uploaded.status_code == 201
        documents.append(uploaded.json()["id"])
    endpoint = f"/api/v1/correspondences/{identifier}/documents"
    first = await client.get(endpoint, params={"offset": 0, "limit": 1})
    second = await client.get(endpoint, params={"offset": 1, "limit": 1})
    assert first.status_code == second.status_code == 200
    assert first.headers["cache-control"] == "private, no-store"
    assert {first.json()[0]["id"], second.json()[0]["id"]} == set(documents)
    assert "storage_key" not in first.json()[0]
    assert "extracted_text" not in first.json()[0]
    additional = await client.get(endpoint, params={"exclude_id": documents[0]})
    assert [item["id"] for item in additional.json()] == [documents[1]]


@pytest.mark.asyncio
async def test_signed_outgoing_document_is_exposed_only_to_an_authorized_reader(client):
    identifier = await make_signed(client)
    outgoing = await client.get("/api/v1/outgoing", params={"correspondence_id": identifier})
    assert outgoing.status_code == 200
    document_id = outgoing.json()[0]["current_document_id"]
    assert document_id is not None
    content = await client.get(f"/api/v1/documents/{document_id}/content")
    assert content.status_code == 200
    assert content.content.startswith(b"%PDF")

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        other_unit = OrganizationalUnit(name="Autre unité", code="OTHER", level=1)
        session.add(other_unit)
        await session.flush()
        session.add(User(
            oidc_subject="other-unit-reader", email="other@example.test",
            display_name="Lecteur externe", organizational_unit_id=other_unit.id,
        ))
        await session.commit()
        other_unit_id = other_unit.id

    async def other_reader():
        return UserContext(
            subject="other-unit-reader", roles=["CASE_OFFICER"], unit_ids=[other_unit_id]
        )

    app.dependency_overrides[current_user] = other_reader
    denied = await client.get(f"/api/v1/documents/{document_id}/content")
    assert denied.status_code == 403
    listed = await client.get(f"/api/v1/correspondences/{identifier}/documents")
    assert listed.status_code == 403


@pytest.mark.asyncio
async def test_quarantined_document_content_is_not_served(client, monkeypatch):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Pièce en quarantaine",
            "received_at": datetime.now(UTC).isoformat(),
            "sender": {"name": "Expéditeur fictif"},
        },
    )
    assert incoming.status_code == 201
    with monkeypatch.context() as patch:
        patch.setattr(ClamAVScanner, "scan", lambda *args: (False, "Analyse refusée"))
        uploaded = await client.post(
            f"/api/v1/correspondences/{incoming.json()['id']}/documents",
            files={"file": ("scan.pdf", b"%PDF-1.4\n", "application/pdf")},
        )
    assert uploaded.status_code == 201
    assert uploaded.json()["security_status"] == "QUARANTINED"
    listed = await client.get(f"/api/v1/correspondences/{incoming.json()['id']}/documents")
    assert listed.status_code == 200
    assert listed.json()[0]["security_status"] == "QUARANTINED"
    result = await client.get(f"/api/v1/documents/{uploaded.json()['id']}/content")
    assert result.status_code == 423
