import json
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, Mock

import pytest
from app.config import Settings, get_settings
from app.db import get_session
from app.keycloak_sessions import KeycloakSession, KeycloakSessionCheck
from app.main import app
from app.models import AuditLog, OrganizationalUnit, Role, RoleCode, User, UserRoleScope
from app.security import _deny_disabled_account, _synchronize_authorization, current_user
from fastapi import HTTPException
from sqlalchemy import select


def _mock_oidc(monkeypatch, claims, realm_roles):
    monkeypatch.setattr("app.security._jwks_client", Mock())
    monkeypatch.setattr("app.security.jwt.decode", lambda *args, **kwargs: claims)
    check = AsyncMock(
        return_value=KeycloakSessionCheck(KeycloakSession.ACTIVE, frozenset(realm_roles))
    )
    monkeypatch.setattr("app.security.check_keycloak_session", check)
    app.dependency_overrides.pop(current_user)
    app.dependency_overrides[get_settings] = lambda: Settings(
        oidc_issuer_url="http://example.test", oidc_jwks_url="http://example.test"
    )
    return check


@pytest.mark.asyncio
async def test_oidc_first_login_provisions_new_account_and_protects_existing_records(
    client, monkeypatch
):
    claims = {
        "sub": "agent-oidc",
        "azp": "sysgec-frontend",
        "iat": 100,
        "email": "Agent@Example.test",
        "preferred_username": "Agent",
        "sysgec_unit_code": "ACTIVE",
        "realm_access": {"roles": ["CASE_OFFICER", "CASE_OFFICER", "offline_access"]},
    }
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        active = OrganizationalUnit(code="ACTIVE", name="Unité active")
        inactive = OrganizationalUnit(code="INACTIVE", name="Unité inactive", is_active=False)
        session.add_all([active, inactive, Role(code=RoleCode.CASE_OFFICER, name="Agent")])
        await session.flush()
        unit_id = active.id
        await session.commit()

    _mock_oidc(monkeypatch, claims, {"CASE_OFFICER"})
    headers = {"Authorization": "Bearer oidc-fixture"}
    for changes in (
        {"sysgec_unit_code": None},
        {"sysgec_unit_code": "UNKNOWN"},
        {"sysgec_unit_code": "INACTIVE"},
        {"sysgec_unit_code": ["ACTIVE"]},
        {"azp": "other-client"},
        {"realm_access": {"roles": ["offline_access"]}},
    ):
        original = claims.copy()
        claims.update(changes)
        assert (await client.get("/api/v1/me", headers=headers)).status_code == 403
        claims.clear()
        claims.update(original)

    created = await client.get("/api/v1/me", headers=headers)
    assert created.status_code == 200
    identity = created.json()
    assert identity["roles"] == ["CASE_OFFICER"]
    assert identity["unit_ids"] == [str(unit_id)]
    assert identity["email"] == "agent@example.test"
    claims["sysgec_unit_code"] = "INACTIVE"
    assert (await client.get("/api/v1/me", headers=headers)).status_code == 403
    claims["sysgec_unit_code"] = "ACTIVE"
    assert (await client.get("/api/v1/me", headers=headers)).json() == identity

    claims.update(sub="other-subject", sysgec_unit_code="ACTIVE")
    assert (await client.get("/api/v1/me", headers=headers)).status_code == 403
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        [actor] = (
            await session.scalars(select(User).where(User.email == "agent@example.test"))
        ).all()
        [scope] = (await session.scalars(select(UserRoleScope))).all()
        assert (scope.user_id, scope.organizational_unit_id) == (actor.id, unit_id)
        actions = (await session.scalars(select(AuditLog.action))).all()
        assert actions.count("OIDC_ACCOUNT_PROVISIONED") == 1
        assert actions.count("OIDC_ACCOUNT_DENIED") == 8
        actor.is_active = False
        await session.commit()
    claims["sub"] = "agent-oidc"
    assert (await client.get("/api/v1/me", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_oidc_transfer_replaces_unit_scopes_and_rejects_stale_tokens(client):
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        previous = actor.organizational_unit_id
        target = OrganizationalUnit(code="TARGET", name="Nouvelle unité")
        other = OrganizationalUnit(code="OTHER", name="Autre unité")
        officer = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        auditor = Role(code=RoleCode.AUDITOR, name="Auditeur")
        session.add_all([target, other, officer, auditor])
        await session.flush()
        session.add_all(
            UserRoleScope(user_id=actor.id, role_id=role_id, organizational_unit_id=unit_id)
            for role_id, unit_id in [
                (officer.id, previous),
                (officer.id, target.id),
                (officer.id, other.id),
                (auditor.id, None),
            ]
        )
        await session.commit()
        client_id = "sysgec-frontend"
        roles = [RoleCode.CASE_OFFICER]
        claims = {"azp": client_id, "sysgec_unit_code": "TARGET", "iat": 200}

        actor = await _synchronize_authorization(
            session, actor, claims, roles, client_id, realm_roles=frozenset(roles)
        )
        assert actor.organizational_unit_id == target.id
        await _synchronize_authorization(
            session, actor, claims | {"iat": 300}, roles, client_id, realm_roles=frozenset(roles)
        )

        for rejected in (
            claims | {"sysgec_unit_code": "OTHER", "iat": 250},
            claims | {"sysgec_unit_code": "OTHER", "iat": 300},
            claims | {"sysgec_unit_code": "MISSING", "iat": 400},
            claims | {"sysgec_unit_code": "OTHER", "iat": 400, "azp": "other-client"},
            {"azp": client_id, "iat": 400},
        ):
            with pytest.raises(HTTPException) as refusal:
                await _synchronize_authorization(
                    session, actor, rejected, roles, client_id, realm_roles=frozenset(roles)
                )
            assert refusal.value.status_code == 403

        scopes = (await session.scalars(select(UserRoleScope))).all()
        assert {(scope.role_id, scope.organizational_unit_id) for scope in scopes} == {
            (officer.id, target.id),
            (officer.id, other.id),
        }
        actions = (await session.scalars(select(AuditLog.action))).all()
        assert actions.count("OIDC_UNIT_SYNCHRONIZED") == 1
        assert actor.organizational_unit_id == target.id
        assert actor.oidc_unit_iat == 300


@pytest.mark.asyncio
async def test_oidc_refresh_reconciles_roles_without_moving_the_account(client, monkeypatch):
    monkeypatch.setattr("app.security.time", lambda: 200)
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        unit = actor.organizational_unit_id
        other = OrganizationalUnit(code="OTHER", name="Autre unité")
        officer = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        reader = Role(code=RoleCode.ARCHIVE_READER, name="Lecteur")
        session.add_all([other, officer, reader])
        await session.flush()
        session.add_all(
            [
                UserRoleScope(user_id=actor.id, role_id=officer.id, organizational_unit_id=unit),
                UserRoleScope(user_id=actor.id, role_id=reader.id),
                UserRoleScope(user_id=actor.id, role_id=reader.id, organizational_unit_id=other.id),
                UserRoleScope(
                    user_id=actor.id, role_id=officer.id, organizational_unit_id=other.id
                ),
            ]
        )
        await session.commit()

        client_id = "sysgec-frontend"
        initial = [RoleCode.CASE_OFFICER]
        elevated = [*initial, RoleCode.ARCHIVE_READER]
        claims = {"azp": client_id, "iat": 100}
        await _synchronize_authorization(
            session, actor, claims, elevated, client_id, realm_roles=frozenset(elevated)
        )
        await _synchronize_authorization(
            session,
            actor,
            claims | {"iat": 200},
            initial,
            client_id,
            realm_roles=frozenset(initial),
        )
        assert actor.organizational_unit_id == unit
        assert actor.oidc_unit_iat is None
        assert actor.oidc_roles_iat == 200
        remaining = (await session.scalars(select(UserRoleScope))).all()
        assert {(scope.role_id, scope.organizational_unit_id) for scope in remaining} == {
            (officer.id, unit),
            (officer.id, other.id),
        }

        for issued_at in (100, 200):
            with pytest.raises(HTTPException) as refusal:
                await _synchronize_authorization(
                    session,
                    actor,
                    claims | {"iat": issued_at},
                    elevated,
                    client_id,
                    realm_roles=frozenset(elevated),
                )
            assert refusal.value.status_code == 403
        with pytest.raises(HTTPException) as refusal:
            await _synchronize_authorization(
                session, actor, claims | {"iat": 300}, [], client_id, realm_roles=frozenset([])
            )
        assert refusal.value.status_code == 403
        assert (await session.scalars(select(UserRoleScope))).all() == []
        assert actor.oidc_roles_iat == 300
        events = (
            await session.scalars(
                select(AuditLog.id).where(AuditLog.action == "OIDC_ROLE_SCOPES_SYNCHRONIZED")
            )
        ).all()
        assert len(events) == 3


@pytest.mark.asyncio
async def test_keycloak_disable_blocks_old_tokens_and_keeps_local_deactivation(client, monkeypatch):
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        role = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        session.add(role)
        await session.commit()
        client_id = "sysgec-frontend"
        claims = {"azp": client_id, "iat": 100}
        roles = [RoleCode.CASE_OFFICER]
        await _synchronize_authorization(
            session, actor, claims, roles, client_id, realm_roles=frozenset(roles)
        )

        with pytest.raises(HTTPException) as denied:
            await _deny_disabled_account(session, actor.oidc_subject, 200)
        assert denied.value.status_code == 403
        assert actor.keycloak_enabled is False
        assert actor.keycloak_disabled_at == 200
        assert actor.is_active is True
        with pytest.raises(HTTPException) as stale:
            await _synchronize_authorization(
                session, actor, claims, roles, client_id, realm_roles=frozenset(roles)
            )
        assert stale.value.status_code == 403
        assert actor.keycloak_enabled is False

        actor.is_active = False
        await session.commit()
        with pytest.raises(HTTPException) as locally_disabled:
            await _synchronize_authorization(
                session,
                actor,
                claims | {"iat": 201},
                roles,
                client_id,
                realm_roles=frozenset(roles),
            )
        assert locally_disabled.value.status_code == 403
        assert actor.keycloak_enabled is True
        assert actor.is_active is False
        events = (await session.scalars(select(AuditLog.action))).all()
        assert events.count("KEYCLOAK_ACCOUNT_DISABLED") == 1
        assert events.count("KEYCLOAK_ACCOUNT_REACTIVATED") == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("token_iat", [100, 150])
async def test_open_session_loses_archive_access_before_relogin(client, monkeypatch, token_iat):
    roles = ["CASE_OFFICER", "ARCHIVE_READER"]
    claims = {
        "sub": "subject-1",
        "azp": "sysgec-frontend",
        "iat": 150,
        "sysgec_unit_code": "BC",
        "realm_access": {"roles": roles},
    }
    monkeypatch.setattr("app.security.time", lambda: 200)
    check = _mock_oidc(monkeypatch, claims, roles)
    headers = {"Authorization": "Bearer oidc-fixture"}
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        session.add_all(Role(code=RoleCode(name), name=name) for name in roles)
        await session.commit()
    assert (await client.get("/api/v1/archive", headers=headers)).status_code == 200

    # A transient failure must neither fall back to the JWT nor erase any scope.
    check.side_effect = HTTPException(status_code=503)
    assert (await client.get("/api/v1/archive", headers=headers)).status_code == 503
    check.side_effect = None
    claims["iat"] = token_iat
    check.return_value = KeycloakSessionCheck(
        KeycloakSession.ACTIVE, frozenset({"CASE_OFFICER", "SYSTEM_ADMIN"})
    )
    assert (await client.get("/api/v1/archive", headers=headers)).status_code == 403
    me = await client.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["roles"] == ["CASE_OFFICER"]
    assert check.await_count == 4
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        assert actor.oidc_roles_iat == 200
        events = (
            await session.scalars(select(AuditLog).where(AuditLog.actor_user_id == actor.id))
        ).all()
        actions = [event.action for event in events]
        assert actions.count("KEYCLOAK_SESSION_CHECK_FAILED") == 1
        assert actions.count("LIST_ARCHIVE_DENIED") == 1
        changes = [
            json.loads(event.metadata_json)
            for event in events
            if event.action == "OIDC_ROLE_SCOPES_SYNCHRONIZED"
        ]
        assert len(changes) == 2
        assert {"previous_roles": sorted(roles), "roles": ["CASE_OFFICER"]} in changes

    # A request carrying an earlier Keycloak snapshot, or an unused token from
    # before the withdrawal, cannot restore privileges after synchronization.
    check.return_value = KeycloakSessionCheck(KeycloakSession.ACTIVE, frozenset(roles))
    for issued_at in (150, 175, 200):
        claims["iat"] = issued_at
        assert (await client.get("/api/v1/archive", headers=headers)).status_code == 403
    claims["iat"] = 201
    assert (await client.get("/api/v1/archive", headers=headers)).status_code == 200

    # A stale token without the role cannot remove it from the newer session.
    claims.update(iat=100, realm_access={"roles": ["CASE_OFFICER"]})
    assert (await client.get("/api/v1/me", headers=headers)).status_code == 403
    claims.update(iat=201, realm_access={"roles": roles})
    assert (await client.get("/api/v1/archive", headers=headers)).status_code == 200

    check.return_value = KeycloakSessionCheck(KeycloakSession.ACTIVE)
    assert (await client.get("/api/v1/me", headers=headers)).status_code == 403
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        assert (await session.scalars(select(UserRoleScope))).all() == []
