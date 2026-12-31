from contextlib import asynccontextmanager
from uuid import UUID

import pytest
from app.db import get_session
from app.models import Document, DocumentSecurityStatus, OcrStatus

pytestmark = pytest.mark.asyncio


async def test_filters_pagination_relevance_and_ocr_excerpt(client):
    ids = []
    for subject, summary in [
        ("Contrat solaire", "Accord public"),
        ("Autre dossier", "Résumé administratif"),
        ("Contrat solaire", "Deuxième accord"),
    ]:
        response = await client.post(
            "/api/v1/incoming",
            json={
                "subject": subject,
                "summary": summary,
                "received_at": "2026-12-21T10:00:00Z",
                "external_reference": "EXT-2026" if len(ids) == 0 else None,
                "sender": {"name": "Service Atlas" if len(ids) == 0 else "Service Delta"},
            },
        )
        assert response.status_code == 201
        ids.append(response.json()["id"])
    first = await client.get(
        "/api/v1/search",
        params={
            "q": "Contrat",
            "mode": "metadata",
            "sort": "relevance",
            "limit": 1,
        },
    )
    assert first.status_code == 200
    assert len(first.json()) == 1
    second = await client.get(
        "/api/v1/search",
        params={
            "q": "Contrat",
            "mode": "metadata",
            "sort": "relevance",
            "limit": 1,
            "offset": 1,
        },
    )
    assert second.status_code == 200
    assert {first.json()[0]["correspondence_id"], second.json()[0]["correspondence_id"]} == {
        ids[0],
        ids[2],
    }
    filtered = await client.get(
        "/api/v1/search",
        params={
            "subject": "solaire",
            "sender": "Atlas",
            "external_reference": "EXT-2026",
            "correspondence_type": "INCOMING",
            "received_date": "2026-12-21",
        },
    )
    assert filtered.status_code == 200
    assert [item["correspondence_id"] for item in filtered.json()] == [ids[0]]
    assert (
        await client.get("/api/v1/search", params={"q": "Contrat", "reference": "absent"})
    ).json() == []
    assert (
        await client.get("/api/v1/search", params={"q": "Contrat", "subject": "%"})
    ).json() == []

    uploaded = await client.post(
        f"/api/v1/correspondences/{ids[1]}/documents",
        files={
            "file": ("scan.pdf", b"%PDF-1.4\n", "application/pdf"),
        },
    )
    assert uploaded.status_code == 201
    async with asynccontextmanager(
        client._transport.app.dependency_overrides[get_session]
    )() as session:
        document = await session.get(Document, UUID(uploaded.json()["id"]))
        document.security_status = DocumentSecurityStatus.CLEAN
        document.ocr_status = OcrStatus.COMPLETED
        document.normalized_text = (
            "Préambule " * 40 + "mention documentaire unique" + " annexe" * 40
        )
        await session.commit()
    ocr = await client.get("/api/v1/search", params={"q": "documentaire", "sort": "relevance"})
    assert ocr.status_code == 200
    assert [item["correspondence_id"] for item in ocr.json()] == [ids[1]]
    assert ocr.json()[0]["snippet_source"] == "document"
    assert "documentaire" in ocr.json()[0]["snippet"]
    prefix = await client.get("/api/v1/search", params={"q": "documenta", "mode": "documents"})
    assert [item["correspondence_id"] for item in prefix.json()] == [ids[1]]
    assert (
        await client.get("/api/v1/search", params={"q": "documentaire", "mode": "metadata"})
    ).json() == []
    assert (await client.get("/api/v1/search", params={"mode": "documents"})).status_code == 422
