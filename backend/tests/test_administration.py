import uuid

import pytest
from app.main import app
from app.schemas import UserContext
from app.security import current_user


@pytest.mark.asyncio
async def test_admin_roles_and_audit_have_separate_permissions(client):
    scopes = await client.get("/api/v1/admin/role-scopes")
    assert scopes.status_code == 200
    assert scopes.json() == []
    assert (await client.get("/api/v1/admin/audit")).status_code == 403

    async def auditor():
        return UserContext(subject="subject-1", roles=["AUDITOR"])

    app.dependency_overrides[current_user] = auditor
    assert (await client.get("/api/v1/admin/role-scopes")).status_code == 403
    response = await client.get("/api/v1/admin/audit")
    assert response.status_code == 200
    entries = response.json()
    assert any(entry["action"] == "ADMIN_READ_DENIED" for entry in entries)
    assert all("metadata_json" not in entry and "resource_id" not in entry for entry in entries)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "in_unit", "enabled"),
    [
        ("FUNCTIONAL_ADMIN", True, {"organization", "identities"}),
        ("SYSTEM_ADMIN", True, {"identities"}),
        ("AUDITOR", True, {"audit"}),
        ("MAIL_OFFICE", True, {"incoming", "tasks", "outgoing", "archives", "search"}),
        ("ROUTING_AUTHORITY", False, {"incoming", "tasks", "outgoing", "archives", "search"}),
        ("CASE_OFFICER", True, {"incoming", "tasks", "outgoing", "search"}),
        ("CASE_OFFICER", False, set()),
        ("APPROVER", True, {"tasks", "outgoing", "search"}),
        ("SIGNATORY", False, {"tasks", "outgoing", "search"}),
        ("ARCHIVE_READER", True, {"archives"}),
    ],
)
async def test_me_returns_navigation_access_for_the_current_role(client, role, in_unit, enabled):
    async def identity():
        return UserContext(
            subject="subject-1", roles=[role], unit_ids=[uuid.uuid4()] if in_unit else []
        )

    app.dependency_overrides[current_user] = identity
    response = await client.get("/api/v1/me")
    assert response.status_code == 200
    assert response.json()["can_create_outgoing"] is (
        role == "MAIL_OFFICE" or (role == "CASE_OFFICER" and in_unit)
    )
    assert {key for key, permitted in response.json()["access"].items() if permitted} == enabled
