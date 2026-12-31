from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from app import worker
from app.config import get_settings
from app.db import get_session
from app.document_services import ClamAVScanner
from app.main import app
from app.models import (
    AuditLog,
    Document,
    DocumentSecurityStatus,
    OcrStatus,
    OrganizationalUnit,
    User,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select

pytestmark = pytest.mark.asyncio


def session_for_test():
    return asynccontextmanager(app.dependency_overrides[get_session])()


@pytest.fixture
def publications(monkeypatch):
    sent = []
    monkeypatch.setattr(get_settings(), "celery_enabled", True)

    def publish(*, args, retry, ignore_result):
        assert retry is False and ignore_result is True
        sent.append(args)

    monkeypatch.setattr(worker.process_document_ocr, "apply_async", publish)
    return sent


async def upload(client, file=("scan.pdf", b"%PDF-1.4\n", "application/pdf")):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Dossier de test",
            "received_at": "2026-12-21T10:00:00Z",
            "sender": {"name": "Expéditeur"},
        },
    )
    assert incoming.status_code == 201
    path = f"/api/v1/correspondences/{incoming.json()['id']}/documents"
    response = await client.post(path, files={"file": file})
    assert response.status_code == 201
    return response.json()


async def test_document_status_is_current_and_scoped(client, publications):
    document = await upload(client)
    identifier = document["id"]
    status_url = f"/api/v1/documents/{identifier}/status"
    status = await client.get(status_url)
    assert status.status_code == 200
    assert status.json() == {
        "id": identifier,
        "ocr_status": "QUEUED",
        "security_status": "CLEAN",
    }
    assert status.headers["cache-control"] == "private, no-store"
    async with session_for_test() as session:
        stored = await session.get(Document, UUID(identifier))
        stored.ocr_status = OcrStatus.FAILED
        other_unit = OrganizationalUnit(name="Autre unité", code="OTHER", level=1)
        session.add(other_unit)
        await session.flush()
        session.add(
            User(
                oidc_subject="other-reader",
                email="other-reader@example.test",
                display_name="Lecteur externe",
                organizational_unit_id=other_unit.id,
            )
        )
        await session.commit()
        other_unit_id = other_unit.id
    assert (await client.get(status_url)).json()["ocr_status"] == "FAILED"

    async def other_reader():
        return UserContext(subject="other-reader", roles=["CASE_OFFICER"], unit_ids=[other_unit_id])

    app.dependency_overrides[current_user] = other_reader
    assert (await client.get(status_url)).status_code == 403
    async with session_for_test() as session:
        entries = await session.scalars(
            select(AuditLog.action).where(AuditLog.resource_id == identifier)
        )
        assert "DOCUMENT_STATUS_READ" in entries.all()


async def test_retry_resets_exhausted_attempts_and_publishes_once(client, publications):
    document = await upload(client)
    identifier = document["id"]
    assert publications == [[identifier]]
    async with session_for_test() as session:
        stored = await session.get(Document, UUID(identifier))
        stored.ocr_status = OcrStatus.FAILED
        stored.ocr_attempts = 3
        stored.ocr_lease_until = datetime.now(UTC) - timedelta(minutes=1)
        stored.failure_reason = "Échec OCR"
        await session.commit()
    for _ in range(2):
        response = await client.post(f"/api/v1/documents/{identifier}/retry-ocr")
        assert response.status_code == 200
        assert response.json()["ocr_status"] == "QUEUED"
    assert publications == [[identifier], [identifier]]
    async with session_for_test() as session:
        stored = await session.get(Document, UUID(identifier))
        assert (stored.ocr_attempts, stored.ocr_lease_until, stored.failure_reason) == (
            0,
            None,
            None,
        )
        assert stored.sha256 == document["sha256"]
        events = await session.scalars(
            select(AuditLog).where(
                AuditLog.action == "DOCUMENT_OCR_RETRIED", AuditLog.resource_id == identifier
            )
        )
        assert len(events.all()) == 1


@pytest.mark.parametrize("state", [OcrStatus.PROCESSING, OcrStatus.COMPLETED])
async def test_retry_preserves_active_or_completed_ocr(client, publications, state):
    identifier = (await upload(client))["id"]
    async with session_for_test() as session:
        stored = await session.get(Document, UUID(identifier))
        stored.ocr_status = state
        stored.ocr_attempts = 2
        stored.extracted_text = "Texte conservé"
        await session.commit()
    assert (await client.post(f"/api/v1/documents/{identifier}/retry-ocr")).status_code == 409
    assert publications == [[identifier]]
    async with session_for_test() as session:
        stored = await session.get(Document, UUID(identifier))
        assert stored.ocr_status == state and stored.ocr_attempts == 2
        assert stored.extracted_text == "Texte conservé"


async def test_broker_unavailable_keeps_durable_work_and_redacts_error(
    client, publications, monkeypatch, caplog
):
    def unavailable(**kwargs):
        raise ConnectionError("détail sensible")

    monkeypatch.setattr(worker.process_document_ocr, "apply_async", unavailable)
    document = await upload(client)
    assert document["ocr_status"] == "QUEUED"
    assert "Publication OCR différée" in caplog.text
    assert "détail sensible" not in caplog.text
    async with session_for_test() as session:
        stored = await session.get(Document, UUID(document["id"]))
        assert stored.ocr_status == OcrStatus.QUEUED
        assert stored.ocr_attempts == 0 and stored.ocr_lease_until is None
        assert stored.failure_reason is None


async def test_no_ocr_for_quarantine_or_office_files(client, publications, monkeypatch):
    docx = await upload(
        client,
        (
            "lettre.docx",
            b"PK\x03\x04",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
    )
    monkeypatch.setattr(ClamAVScanner, "scan", lambda self, data: (False, "Quarantaine"))
    scan = await upload(client)
    for document, status in [(docx, 415), (scan, 423)]:
        assert document["ocr_status"] == "NOT_REQUESTED"
        response = await client.post(f"/api/v1/documents/{document['id']}/retry-ocr")
        assert response.status_code == status
    assert publications == []


async def test_search_only_indexes_completed_clean_documents(client, publications):
    document = await upload(client)
    for state, security, visible in [
        (OcrStatus.FAILED, DocumentSecurityStatus.CLEAN, False),
        (OcrStatus.COMPLETED, DocumentSecurityStatus.QUARANTINED, False),
        (OcrStatus.COMPLETED, DocumentSecurityStatus.CLEAN, True),
    ]:
        async with session_for_test() as session:
            stored = await session.get(Document, UUID(document["id"]))
            stored.ocr_status = state
            stored.security_status = security
            stored.normalized_text = "مراسلة"
            await session.commit()
        response = await client.get("/api/v1/search", params={"q": "مُرَاسَلة"})
        assert response.status_code == 200
        assert [row["correspondence_id"] for row in response.json()] == (
            [document["correspondence_id"]] if visible else []
        )
        ocr_only = await client.get("/api/v1/search", params={"q": "مُرَاسَلة", "mode": "documents"})
        assert ocr_only.status_code == 200
        assert ocr_only.json() == response.json()
        metadata_only = await client.get(
            "/api/v1/search", params={"q": "مُرَاسَلة", "mode": "metadata"}
        )
        assert metadata_only.status_code == 200
        assert metadata_only.json() == []
