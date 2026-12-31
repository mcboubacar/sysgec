import asyncio
from collections import Counter

import httpx
import pytest
from app.config import Settings
from app.keycloak_sessions import KeycloakSession, ServiceTokenCache, check_keycloak_session
from fastapi import HTTPException


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("introspection", "enabled", "expected"),
    [
        ({"active": True, "sub": "agent"}, None, KeycloakSession.ACTIVE),
        ({"active": False}, False, KeycloakSession.ACCOUNT_DISABLED),
        ({"active": False}, True, KeycloakSession.INACTIVE),
        ({"active": True, "sub": "unexpected"}, None, None),
    ],
)
async def test_keycloak_lifecycle_uses_authoritative_account_status(
    introspection, enabled, expected
):
    settings = Settings(
        oidc_issuer_url="https://public.example.test/realms/sysgec",
        oidc_keycloak_internal_url="https://internal.example.test",
        oidc_lifecycle_client_secret="test-fixture",
    )
    paths = []

    def respond(request):
        assert request.url.host == "internal.example.test"
        paths.append(request.url.path)
        if request.url.path.endswith("/introspect"):
            return httpx.Response(200, json=introspection)
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "test-service-token"})
        assert request.headers["authorization"] == "Bearer test-service-token"
        if introspection["active"]:
            assert (
                request.url.path == "/admin/realms/sysgec/users/agent/role-mappings/realm/composite"
            )
            return httpx.Response(200, json=[{"name": "CASE_OFFICER", "clientRole": False}])
        assert request.url.path == "/admin/realms/sysgec/users/agent"
        return httpx.Response(200, json={"enabled": enabled})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        if expected is None:
            with pytest.raises(HTTPException) as unavailable:
                await check_keycloak_session(settings, "test-user-token", "agent", client)
            assert unavailable.value.status_code == 503
        else:
            check = await check_keycloak_session(settings, "test-user-token", "agent", client)
            assert check.state == expected
            assert check.realm_roles == ({"CASE_OFFICER"} if introspection["active"] else set())

    assert len(paths) == (1 if expected is None else 3)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "payload"),
    [
        (403, []),
        (404, []),
        (503, []),
        (200, {}),
        (200, [{"name": "ARCHIVE_READER"}, {}]),
        (200, [{"name": "ARCHIVE_READER", "clientRole": True}]),
        (200, [{"name": "  "}]),
        (200, [{"name": ["CASE_OFFICER"]}]),
    ],
)
async def test_unreliable_mappings_are_never_used_as_authorization(status, payload):
    settings = Settings(
        oidc_issuer_url="https://public.example.test/realms/sysgec",
        oidc_lifecycle_client_secret="test-fixture",
    )

    def respond(request):
        if request.url.path.endswith("/introspect"):
            return httpx.Response(200, json={"active": True, "sub": "agent"})
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "test-service-token"})
        assert request.url.path.endswith("/role-mappings/realm/composite")
        return httpx.Response(status, json=payload)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(HTTPException) as unavailable:
            await check_keycloak_session(settings, "test-user-token", "agent", client)
    assert unavailable.value.status_code == 503


@pytest.fixture
def lifecycle_settings():
    return Settings(
        oidc_issuer_url="https://issuer.example.test/realms/sysgec",
        oidc_lifecycle_client_secret="test-fixture",
    )


@pytest.mark.asyncio
async def test_concurrent_checks_share_only_service_credentials(lifecycle_settings):
    cache = ServiceTokenCache()
    counts = Counter()
    roles = [{"name": "CASE_OFFICER"}]

    async def respond(request):
        operation = request.url.path.split("/")[-1]
        counts[operation] += 1
        if operation == "introspect":
            return httpx.Response(200, json={"active": True, "sub": "agent"})
        if operation == "token":
            await asyncio.sleep(0)
            return httpx.Response(200, json={"access_token": "service", "expires_in": 300})
        assert request.headers["authorization"] == "Bearer service"
        return httpx.Response(200, json=roles)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:

        async def check():
            return await check_keycloak_session(lifecycle_settings, "user", "agent", client, cache)

        results = await asyncio.gather(*(check() for _ in range(16)))
        assert all(result.realm_roles == {"CASE_OFFICER"} for result in results)
        roles.clear()
        assert not (await check()).realm_roles
    assert counts == {"token": 1, "introspect": 17, "composite": 17}


@pytest.mark.asyncio
@pytest.mark.parametrize("lifetime,ttl", [(300, 60), (25, 15), (9, 0), (None, 0), ("90", 0)])
async def test_service_credential_lifetime(monkeypatch, lifetime, ttl):
    now = 100
    monkeypatch.setattr("app.keycloak_sessions.monotonic", lambda: now)
    cache = ServiceTokenCache()
    grants = 0

    def respond(request):
        nonlocal grants
        grants += 1
        return httpx.Response(200, json={"access_token": f"grant-{grants}", "expires_in": lifetime})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        args = client, "https://issuer.example.test/token", ("app", "fixture")
        first = await cache.get(*args)
        assert first.value not in repr(first)
        if ttl:
            now += ttl - 1
            assert await cache.get(*args) is first
            now += 1
        second = await cache.get(*args)
        assert second.value == "grant-2"
        if ttl:
            cache.invalidate(first)
            assert await cache.get(*args) is second


@pytest.mark.asyncio
@pytest.mark.parametrize("statuses", [(401, 200), (401, 401), (403,), (503,)])
async def test_service_rejection_has_one_bounded_retry(lifecycle_settings, statuses):
    grants = 0
    reads = 0

    def respond(request):
        nonlocal grants, reads
        if request.url.path.endswith("/introspect"):
            return httpx.Response(200, json={"active": False})
        if request.url.path.endswith("/token"):
            grants += 1
            return httpx.Response(200, json={"access_token": f"grant-{grants}", "expires_in": 300})
        reads += 1
        assert request.headers["authorization"] == f"Bearer grant-{reads}"
        return httpx.Response(statuses[reads - 1], json={"enabled": False})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        check = check_keycloak_session(
            lifecycle_settings, "user", "agent", client, ServiceTokenCache()
        )
        if statuses[-1] == 200:
            assert (await check).state == KeycloakSession.ACCOUNT_DISABLED
        else:
            with pytest.raises(HTTPException) as exc:
                await check
            assert exc.value.status_code == 503
    assert reads == grants == len(statuses)
