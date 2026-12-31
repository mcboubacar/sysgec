import uuid

import pytest
from app.main import app
from app.schemas import UserContext
from app.security import current_user


@pytest.mark.asyncio
async def test_directory_is_curated_and_does_not_import_correspondence_parties(client):
    created = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Courrier de recette",
            "received_at": "2026-12-30T10:00:00Z",
            "sender": {"name": "Correspondant privé"},
        },
    )
    assert created.status_code == 201
    assert (await client.get("/api/v1/directory/contacts")).json() == []

    saved = await client.post(
        "/api/v1/directory/contacts",
        json={
            "name": "Contact partagé",
            "organization": "Administration",
            "email": "contact@example.test",
        },
    )
    assert saved.status_code == 201
    contact_id = saved.json()["id"]
    assert (await client.get("/api/v1/directory/contacts?q=partag")).json()[0]["id"] == contact_id
    assert (await client.get("/api/v1/directory/contacts?q=privé")).json() == []

    updated = await client.put(
        f"/api/v1/directory/contacts/{contact_id}",
        json={"name": "Contact corrigé", "organization": "Administration"},
    )
    assert updated.status_code == 200
    fetched = await client.get(f"/api/v1/directory/contacts/{contact_id}")
    assert fetched.json()["name"] == "Contact corrigé"
    assert (await client.get(f"/api/v1/directory/contacts/{uuid.uuid4()}")).status_code == 404


@pytest.mark.asyncio
async def test_directory_permissions(client):
    async def reader():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[uuid.uuid4()])

    app.dependency_overrides[current_user] = reader
    assert (await client.get("/api/v1/directory/contacts")).status_code == 200
    denied = await client.post("/api/v1/directory/contacts", json={"name": "Refusé"})
    assert denied.status_code == 403

    async def outsider():
        return UserContext(subject="subject-1", roles=["ARCHIVE_READER"])

    app.dependency_overrides[current_user] = outsider
    assert (await client.get("/api/v1/directory/contacts")).status_code == 403
