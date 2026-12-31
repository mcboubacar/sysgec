from contextlib import asynccontextmanager
from uuid import UUID

import pytest
from app.db import get_session
from app.main import app
from app.models import ArchiveRecord, Correspondence, OrganizationalUnit
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select

pytestmark = pytest.mark.asyncio


async def test_links_are_bidirectional_and_respect_each_correspondence_scope(client):
    async def create(subject: str):
        response = await client.post(
            "/api/v1/incoming",
            json={
                "subject": subject,
                "received_at": "2026-12-27T10:00:00Z",
                "sender": {"name": "Service émetteur"},
            },
        )
        assert response.status_code == 201
        return response.json()

    first = await create("Premier courrier")
    second = await create("Deuxième courrier")
    third = await create("Courrier confidentiel")
    path = f"/api/v1/correspondences/{first['id']}/links"
    result = await client.post(
        path,
        json={
            "expected_row_version": first["row_version"],
            "target_reference": second["reference"],
            "relation": "RELATED_TO",
        },
    )
    assert result.status_code == 201, result.text
    assert result.json()["reference"] == second["reference"]
    assert (await client.get(path)).json()[0]["direction"] == "source_to_target"
    reverse = await client.get(f"/api/v1/correspondences/{second['id']}/links")
    assert reverse.json()[0]["direction"] == "target_to_source"
    assert (
        await client.post(
            path,
            json={
                "expected_row_version": first["row_version"] + 1,
                "target_reference": second["reference"],
                "relation": "RELATED_TO",
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            path,
            json={
                "expected_row_version": first["row_version"] + 1,
                "target_reference": first["reference"],
                "relation": "RELATED_TO",
            },
        )
    ).status_code == 422
    assert (
        await client.post(
            path,
            json={
                "expected_row_version": first["row_version"] + 1,
                "target_reference": third["reference"],
                "relation": "REMINDER_OF",
            },
        )
    ).status_code == 201

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        unit = await session.scalar(
            select(OrganizationalUnit).where(OrganizationalUnit.code == "BC")
        )
        assert unit is not None
        for document in (first, second):
            item = await session.get(Correspondence, UUID(document["id"]))
            assert item is not None
            item.responsible_unit_id = unit.id
            item.archive_status = "ARCHIVED"
            session.add(ArchiveRecord(correspondence_id=item.id, retention_rule="10 ans"))
        hidden = await session.get(Correspondence, UUID(third["id"]))
        assert hidden is not None
        hidden.confidentiality = "CONFIDENTIAL"
        hidden.responsible_unit_id = unit.id
        hidden.archive_status = "ARCHIVED"
        session.add(ArchiveRecord(correspondence_id=hidden.id, retention_rule="10 ans"))
        await session.commit()

    previous = app.dependency_overrides[current_user]

    async def scoped_user():
        return UserContext(subject="subject-1", roles=["ARCHIVE_READER"], unit_ids=[unit.id])

    app.dependency_overrides[current_user] = scoped_user
    try:
        visible = await client.get(path)
        assert visible.status_code == 200
        assert [row["reference"] for row in visible.json()] == [second["reference"]]
        archives = await client.get("/api/v1/archive", params={"reference": first["reference"]})
        assert archives.status_code == 200
        assert [link["reference"] for link in archives.json()[0]["links"]] == [second["reference"]]
        assert (await client.get(f"/api/v1/correspondences/{third['id']}/links")).status_code == 404
        assert (
            await client.post(
                path,
                json={
                    "expected_row_version": first["row_version"] + 2,
                    "target_reference": second["reference"],
                    "relation": "FOLLOW_UP_TO",
                },
            )
        ).status_code == 403
    finally:
        app.dependency_overrides[current_user] = previous
