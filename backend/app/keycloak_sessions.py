import asyncio
from dataclasses import dataclass, field
from enum import StrEnum
from time import monotonic
from urllib.parse import quote, urlsplit

import httpx
from fastapi import HTTPException

from app.config import Settings
from app.observability import KEYCLOAK_SERVICE_GRANTS


class KeycloakSession(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ACCOUNT_DISABLED = "account_disabled"


@dataclass(frozen=True)
class KeycloakSessionCheck:
    state: KeycloakSession
    realm_roles: frozenset[str] = frozenset()


@dataclass(frozen=True)
class KeycloakCandidateCheck:
    enabled: bool
    realm_roles: frozenset[str] = frozenset()


@dataclass(frozen=True)
class _ServiceToken:
    value: str = field(repr=False)
    expires_at: float
    endpoint: str
    client_id: str


class ServiceTokenCache:
    """One short-lived service credential per API lifespan, never user data."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._token: _ServiceToken | None = None

    async def get(
        self, client: httpx.AsyncClient, endpoint: str, auth: tuple[str, str]
    ) -> _ServiceToken:
        # Bound queueing as well as the HTTP request if the issuer is down.
        async with asyncio.timeout(3), self._lock:
            now = monotonic()
            token = self._token
            if (
                token is not None
                and token.endpoint == endpoint
                and token.client_id == auth[0]
                and now < token.expires_at
            ):
                return token
            self._token = None
            KEYCLOAK_SERVICE_GRANTS.inc()
            response = await client.post(
                endpoint, data={"grant_type": "client_credentials"}, auth=auth
            )
            response.raise_for_status()
            payload = response.json()
            value = payload["access_token"]
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Jeton de service Keycloak attendu")
            lifetime = payload.get("expires_in")
            ttl = min(lifetime - 10, 60) if type(lifetime) is int and lifetime > 10 else 0
            token = _ServiceToken(value, now + ttl, endpoint, auth[0])
            if ttl:
                self._token = token
            return token

    def invalidate(self, rejected: _ServiceToken) -> None:
        # A late 401 must not evict a credential another request just refreshed.
        if self._token is rejected:
            self._token = None


def _realm_roles(payload: object) -> frozenset[str]:
    if not isinstance(payload, list):
        raise ValueError("Liste de rôles Keycloak attendue")
    names = set()
    for mapping in payload:
        if not isinstance(mapping, dict) or mapping.get("clientRole", False) is not False:
            raise ValueError("Rôle de domaine Keycloak attendu")
        name = mapping.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Nom de rôle Keycloak attendu")
        names.add(name)
    return frozenset(names)


async def check_keycloak_candidate(
    settings: Settings,
    subject: str,
    client: httpx.AsyncClient | None,
    service_tokens: ServiceTokenCache | None,
) -> KeycloakCandidateCheck:
    """Read a candidate's current account state and roles, without caching either."""
    secret = settings.oidc_lifecycle_client_secret
    issuer = urlsplit(settings.oidc_issuer_url)
    origin = urlsplit(settings.oidc_keycloak_internal_url or settings.oidc_issuer_url)
    prefix, separator, realm = issuer.path.rstrip("/").rpartition("/realms/")
    if (
        client is None
        or not secret
        or not secret.get_secret_value()
        or not separator
        or not realm
        or "/" in realm
        or origin.scheme not in {"https", "http"}
        or not origin.hostname
        or not subject
    ):
        raise HTTPException(status_code=503, detail="Contrôle des candidats Keycloak non configuré")

    base = f"{origin.scheme}://{origin.netloc}{prefix}"
    oidc_url = f"{base}/realms/{realm}/protocol/openid-connect"
    user_url = f"{base}/admin/realms/{realm}/users/{quote(subject, safe='')}"
    auth = (settings.oidc_lifecycle_client_id, secret.get_secret_value())
    cache = service_tokens or ServiceTokenCache()

    async def admin_get(url: str) -> httpx.Response:
        for _ in range(2):
            credential = await cache.get(client, f"{oidc_url}/token", auth)
            response = await client.get(
                url, headers={"Authorization": f"Bearer {credential.value}"}
            )
            if response.status_code != 401:
                return response
            cache.invalidate(credential)
        return response

    try:
        account = await admin_get(user_url)
        if account.status_code == 404:
            return KeycloakCandidateCheck(False)
        account.raise_for_status()
        payload = account.json()
        if not isinstance(payload, dict) or type(payload.get("enabled")) is not bool:
            raise ValueError("État du candidat Keycloak inattendu")
        if payload["enabled"] is False:
            return KeycloakCandidateCheck(False)
        roles = await admin_get(f"{user_url}/role-mappings/realm/composite")
        roles.raise_for_status()
        return KeycloakCandidateCheck(True, _realm_roles(roles.json()))
    except (httpx.HTTPError, TimeoutError, AttributeError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=503, detail="Vérification des candidats Keycloak indisponible"
        ) from None


async def check_keycloak_session(
    settings: Settings,
    token: str,
    subject: str,
    client: httpx.AsyncClient | None,
    service_tokens: ServiceTokenCache | None = None,
) -> KeycloakSessionCheck:
    secret = settings.oidc_lifecycle_client_secret
    issuer = urlsplit(settings.oidc_issuer_url)
    origin = urlsplit(settings.oidc_keycloak_internal_url or settings.oidc_issuer_url)
    prefix, separator, realm = issuer.path.rstrip("/").rpartition("/realms/")
    if (
        client is None
        or not secret
        or not secret.get_secret_value()
        or not separator
        or not realm
        or "/" in realm
        or origin.scheme not in {"https", "http"}
        or not origin.hostname
    ):
        raise HTTPException(status_code=503, detail="Contrôle de session Keycloak non configuré")

    base = f"{origin.scheme}://{origin.netloc}{prefix}"
    oidc_url = f"{base}/realms/{realm}/protocol/openid-connect"
    auth = (settings.oidc_lifecycle_client_id, secret.get_secret_value())
    try:
        response = await client.post(
            f"{oidc_url}/token/introspect",
            data={"token": token, "token_type_hint": "access_token"},
            auth=auth,
        )
        response.raise_for_status()
        introspection = response.json()
        active = introspection.get("active")
        if type(active) is not bool or (active and introspection.get("sub") != subject):
            raise ValueError("Réponse d’introspection inattendue")

        user_url = f"{base}/admin/realms/{realm}/users/{quote(subject, safe='')}"
        url = f"{user_url}/role-mappings/realm/composite" if active else user_url
        cache = service_tokens or ServiceTokenCache()
        for _ in range(2):
            credential = await cache.get(client, f"{oidc_url}/token", auth)
            account = await client.get(url, headers={"Authorization": f"Bearer {credential.value}"})
            if account.status_code != 401:
                break
            cache.invalidate(credential)
        if active:
            # Introspection can repeat the roles captured when the token was issued.
            account.raise_for_status()
            return KeycloakSessionCheck(KeycloakSession.ACTIVE, _realm_roles(account.json()))

        if account.status_code == 404:
            return KeycloakSessionCheck(KeycloakSession.ACCOUNT_DISABLED)
        account.raise_for_status()
        enabled = account.json()["enabled"]
        if enabled is False:
            return KeycloakSessionCheck(KeycloakSession.ACCOUNT_DISABLED)
        if enabled is True:
            return KeycloakSessionCheck(KeycloakSession.INACTIVE)
        raise ValueError("État du compte Keycloak inattendu")
    except (httpx.HTTPError, TimeoutError, AttributeError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=503, detail="Vérification de la session Keycloak indisponible"
        ) from None
