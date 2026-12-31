from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.db import get_session
from app.document_services import ClamAVScanner
from app.main import app
from app.models import Correspondence, IncomingStatus
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import text


@pytest.mark.asyncio
async def test_add_final_archive_scan_once_with_antivirus_check(client, monkeypatch):
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        await session.execute(text("PRAGMA foreign_keys = ON"))
        assert await session.scalar(text("PRAGMA foreign_keys")) == 1

    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Courrier à compléter",
            "received_at": datetime.now(UTC).isoformat(),
            "sender": {"name": "Administration partenaire"},
        },
    )
    assert incoming.status_code == 201
    incoming_id = UUID(incoming.json()["id"])
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        item = await session.get(Correspondence, incoming_id)
        assert item is not None
        item.status = IncomingStatus.CLOSED_WITH_REPLY
        await session.commit()

    url = f"/api/v1/archive/{incoming_id}/document"
    pdf = b"%PDF-1.4\n"
    files = {"file": ("scan.pdf", pdf, "application/pdf")}
    assert (await client.post(url, files=files)).status_code == 409
    path = f"/api/v1/correspondences/{incoming_id}/archive"
    for extra, status in [({}, 409), ({"missing_document_reason": "  "}, 422)]:
        result = await client.post(path, json={"retention_rule": "Démonstration", **extra})
        assert result.status_code == status
    archived = await client.post(
        f"/api/v1/correspondences/{incoming_id}/archive",
        json={"retention_rule": "Démonstration", "missing_document_reason": "Reprise papier"},
    )
    assert archived.status_code == 200
    assert (await client.get("/api/v1/archive")).json()[0]["can_add_final_scan"] is True

    office_user = app.dependency_overrides[current_user]

    async def routing_authority():
        return UserContext(subject="subject-1", roles=["ROUTING_AUTHORITY"])

    app.dependency_overrides[current_user] = routing_authority
    assert (await client.post(url, files=files)).status_code == 403
    app.dependency_overrides[current_user] = office_user
    text_file = {"file": ("scan.txt", b"texte", "text/plain")}
    assert (await client.post(url, files=text_file)).status_code == 415

    with monkeypatch.context() as patch:
        patch.setattr(ClamAVScanner, "scan", lambda *args: (False, "Fichier suspect"))
        assert (await client.post(url, files=files)).status_code == 423
        assert (await client.get(url)).status_code == 404

    assert (await client.post(url, files=files)).status_code == 204
    assert (await client.post(url, files=files)).status_code == 409
    result = await client.get(url)
    assert result.status_code == 200
    assert result.content == pdf
    assert (await client.get("/api/v1/archive")).json()[0]["can_add_final_scan"] is False
