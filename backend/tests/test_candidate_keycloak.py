from contextlib import asynccontextmanager
from uuid import UUID

import httpx
import pytest
from app.config import Settings
from app.db import get_session
from app.keycloak_sessions import (
    KeycloakCandidateCheck,
    ServiceTokenCache,
    check_keycloak_candidate,
)
from app.main import _keycloak_candidate_lookup, app
from app.models import (
    Assignment,
    AuditLog,
    ConfidentialityLevel,
    Correspondence,
    IncomingStatus,
    OrganizationalUnit,
    Role,
    RoleCode,
    User,
    UserRoleScope,
)
from app.schemas import UserContext
from app.security import current_user
from fastapi import HTTPException
from sqlalchemy import select

pytestmark = pytest.mark.asyncio


async def test_keycloak_candidate_roles_are_fresh_while_only_service_token_is_cached():
    settings = Settings(
        oidc_issuer_url="https://public.example.test/realms/sysgec",
        oidc_keycloak_internal_url="https://internal.example.test",
        oidc_lifecycle_client_secret="test-fixture",
    )
    roles = {"CASE_OFFICER", "CLEARANCE_RESTRICTED"}
    calls = {"token": 0, "account": 0, "roles": 0}

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "internal.example.test"
        path = request.url.path
        if path.endswith("/token"):
            calls["token"] += 1
            return httpx.Response(200, json={"access_token": "service-fixture", "expires_in": 60})
        assert request.headers["authorization"] == "Bearer service-fixture"
        if path.endswith("/role-mappings/realm/composite"):
            calls["roles"] += 1
            return httpx.Response(
                200, json=[{"name": role, "clientRole": False} for role in sorted(roles)]
            )
        assert path.endswith("/users/candidate")
        calls["account"] += 1
        return httpx.Response(200, json={"enabled": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        cache = ServiceTokenCache()
        first = await check_keycloak_candidate(settings, "candidate", client, cache)
        roles.remove("CASE_OFFICER")
        second = await check_keycloak_candidate(settings, "candidate", client, cache)
    assert first.realm_roles == {"CASE_OFFICER", "CLEARANCE_RESTRICTED"}
    assert second.realm_roles == {"CLEARANCE_RESTRICTED"}
    assert calls == {"token": 1, "account": 2, "roles": 2}


@pytest.mark.parametrize(
    "account_status,account_payload,role_status,role_payload",
    [
        (
            404,
            {},
            200,
            [],
        ),
        (
            200,
            {"enabled": False},
            200,
            [],
        ),
        (
            200,
            {"enabled": "yes"},
            200,
            [],
        ),
        (
            200,
            {"enabled": True},
            503,
            [],
        ),
        (
            200,
            {"enabled": True},
            200,
            [{"name": "CASE_OFFICER", "clientRole": True}],
        ),
    ],
)
async def test_candidate_check_fails_closed(
    account_status, account_payload, role_status, role_payload
):
    settings = Settings(
        oidc_issuer_url="https://public.example.test/realms/sysgec",
        oidc_lifecycle_client_secret="test-fixture",
    )

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "service-fixture"})
        if request.url.path.endswith("/role-mappings/realm/composite"):
            return httpx.Response(role_status, json=role_payload)
        return httpx.Response(account_status, json=account_payload)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        if account_status == 404 or account_payload.get("enabled") is False:
            state = await check_keycloak_candidate(
                settings, "candidate", client, ServiceTokenCache()
            )
            assert state == KeycloakCandidateCheck(False)
        else:
            with pytest.raises(HTTPException) as failure:
                await check_keycloak_candidate(settings, "candidate", client, ServiceTokenCache())
            assert failure.value.status_code == 503


async def test_candidate_list_and_direct_assignment_reflect_current_keycloak_roles(client):
    incoming = await client.post(
        "/api/v1/incoming",
        json={
            "subject": "Ventilation de recette",
            "received_at": "2026-12-30T12:00:00Z",
            "sender": {"name": "Source fictive"},
        },
    )
    assert incoming.status_code == 201
    identifier = incoming.json()["id"]
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        root = await session.scalar(
            select(OrganizationalUnit).where(OrganizationalUnit.code == "BC")
        )
        unit = OrganizationalUnit(code="CAND", name="Unité cible", parent_id=root.id, level=2)
        session.add(unit)
        await session.flush()
        candidate = User(
            oidc_subject="candidate",
            email="candidate@example.test",
            display_name="Agent candidat",
            organizational_unit_id=unit.id,
        )
        treatment = Role(code=RoleCode.CASE_OFFICER, name="Agent de traitement")
        clearance = Role(code=RoleCode.CLEARANCE_RESTRICTED, name="Habilitation restreinte")
        session.add_all([unit, candidate, treatment, clearance])
        await session.flush()
        session.add_all(
            [
                UserRoleScope(
                    user_id=candidate.id, role_id=treatment.id, organizational_unit_id=unit.id
                ),
                UserRoleScope(
                    user_id=candidate.id, role_id=clearance.id, organizational_unit_id=unit.id
                ),
            ]
        )
        correspondence = await session.get(Correspondence, UUID(identifier))
        correspondence.status = IncomingStatus.PENDING_ROUTING
        candidate_id = candidate.id
        unit_id = unit.id
        root_id = root.id
        await session.commit()

    async def router():
        return UserContext(
            subject="subject-1",
            roles=["ROUTING_AUTHORITY", "CLEARANCE_RESTRICTED"],
            unit_ids=[root_id],
        )

    state = {"enabled": True, "roles": {"CASE_OFFICER", "CLEARANCE_RESTRICTED"}, "outage": False}

    async def candidate_lookup():
        async def lookup(_subject: str):
            if state["outage"]:
                raise HTTPException(status_code=503, detail="Keycloak indisponible")
            return KeycloakCandidateCheck(state["enabled"], frozenset(state["roles"]))

        return lookup

    app.dependency_overrides[current_user] = router
    app.dependency_overrides[_keycloak_candidate_lookup] = candidate_lookup
    path = f"/api/v1/correspondences/{identifier}"
    params = {"unit_id": str(unit_id)}
    listing = await client.get(path + "/eligible-assignees", params=params)
    assert listing.status_code == 200
    assert [row["id"] for row in listing.json()] == [str(candidate_id)]

    state["roles"] = {"CLEARANCE_RESTRICTED"}
    assert (await client.get(path + "/eligible-assignees", params=params)).json() == []
    assign = await client.post(
        path + "/assign",
        json={
            "expected_row_version": incoming.json()["row_version"],
            "organizational_unit_id": str(unit_id),
            "assigned_user_id": str(candidate_id),
            "purpose": "ACTION",
        },
    )
    assert assign.status_code == 400

    state["enabled"] = False
    state["roles"] = {"CASE_OFFICER", "CLEARANCE_RESTRICTED"}
    assert (await client.get(path + "/eligible-assignees", params=params)).json() == []

    state["enabled"] = True
    state["roles"] = {"CASE_OFFICER"}
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        correspondence = await session.get(Correspondence, UUID(identifier))
        correspondence.confidentiality = ConfidentialityLevel.RESTRICTED
        await session.commit()
    assert (await client.get(path + "/eligible-assignees", params=params)).json() == []
    assert (
        await client.post(
            path + "/assign",
            json={
                "expected_row_version": incoming.json()["row_version"],
                "organizational_unit_id": str(unit_id),
                "assigned_user_id": str(candidate_id),
                "purpose": "ACTION",
            },
        )
    ).status_code == 400
    state["roles"] = {"CASE_OFFICER", "CLEARANCE_RESTRICTED"}
    assert len((await client.get(path + "/eligible-assignees", params=params)).json()) == 1

    state["outage"] = True
    unavailable = await client.get(path + "/eligible-assignees", params=params)
    assert unavailable.status_code == 503
    assert (
        await client.post(
            path + "/assign",
            json={
                "expected_row_version": incoming.json()["row_version"],
                "organizational_unit_id": str(unit_id),
                "assigned_user_id": str(candidate_id),
                "purpose": "ACTION",
            },
        )
    ).status_code == 503
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        correspondence = await session.get(Correspondence, UUID(identifier))
        assignments = list(
            await session.scalars(
                select(Assignment).where(Assignment.correspondence_id == correspondence.id)
            )
        )
        actions = list(await session.scalars(select(AuditLog.action)))
    assert correspondence.status == IncomingStatus.PENDING_ROUTING
    assert assignments == []
    assert "ASSIGNMENT_DENIED" in actions
    assert "KEYCLOAK_CANDIDATE_CHECK_FAILED" in actions
