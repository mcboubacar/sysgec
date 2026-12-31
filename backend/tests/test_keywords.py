from contextlib import asynccontextmanager
from uuid import UUID

import pytest
from app.db import get_session
from app.main import app
from app.models import ArchiveRecord, AuditLog, Correspondence, OrganizationalUnit
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select

pytestmark = pytest.mark.asyncio


async def test_keywords_on_existing_correspondence_are_searchable_and_scoped(client):
    created = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Courrier à classer",
            "received_at": "2026-12-27T10:00:00Z",
            "sender": {"name": "Service émetteur"},
        },
    )
    assert created.status_code == 201
    identifier = created.json()["id"]
    path = f"/api/v1/correspondences/{identifier}/keywords"
    assert (await client.get(path)).json() == []
    updated = await client.put(
        path,
        json={
            "expected_row_version": created.json()["row_version"],
            "keywords": [" Finance ", "finance", "Éducation", "المدرسة"],
        },
    )
    assert updated.status_code == 200
    assert len(updated.json()) == 3
    assert len((await client.get(path)).json()) == 3
    assert [
        row["correspondence_id"]
        for row in (await client.get("/api/v1/search", params={"keyword": "FINANCE"})).json()
    ] == [identifier]
    keyword_hit = (
        await client.get("/api/v1/search", params={"q": "éducation", "mode": "metadata"})
    ).json()
    assert keyword_hit[0]["correspondence_id"] == identifier
    assert "Éducation" in keyword_hit[0]["snippet"]
    assert (await client.get("/api/v1/search", params={"keyword": "inconnu"})).json() == []
    assert (
        await client.put(
            path,
            json={"expected_row_version": created.json()["row_version"], "keywords": ["inconnu"]},
        )
    ).status_code == 409
    assert (
        await client.put(path, json={"expected_row_version": 2, "keywords": ["   "]})
    ).status_code == 422

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        item = await session.get(Correspondence, UUID(identifier))
        unit = await session.scalar(
            select(OrganizationalUnit).where(OrganizationalUnit.code == "BC")
        )
        assert item is not None and unit is not None
        item.responsible_unit_id = unit.id
        item.archive_status = "ARCHIVED"
        session.add(ArchiveRecord(correspondence_id=item.id, retention_rule="10 ans"))
        await session.commit()

    previous = app.dependency_overrides[current_user]

    async def reader():
        return UserContext(subject="subject-1", roles=["ARCHIVE_READER"], unit_ids=[unit.id])

    app.dependency_overrides[current_user] = reader
    try:
        assert len((await client.get(path)).json()) == 3
        assert (
            await client.put(path, json={"expected_row_version": 2, "keywords": ["autre"]})
        ).status_code == 403
        archive = await client.get("/api/v1/archive", params={"keyword": "finance"})
        assert [row["correspondence_id"] for row in archive.json()] == [identifier]
    finally:
        app.dependency_overrides[current_user] = previous
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actions = (await session.scalars(select(AuditLog.action))).all()
        assert "KEYWORDS_UPDATED" in actions and "KEYWORDS_UPDATE_DENIED" in actions
