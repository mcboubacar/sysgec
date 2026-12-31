import json
import logging
import re
from functools import lru_cache
from time import time
from typing import Any, NoReturn
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_session
from app.keycloak_sessions import KeycloakSession, check_keycloak_session
from app.models import AuditLog, OrganizationalUnit, Role, RoleCode, User, UserRoleScope
from app.schemas import UserContext

bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)
UNIT_CODE = re.compile(r"[A-Z0-9_-]{2,50}")


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url)


async def _deny_account(session: AsyncSession, subject: str, actor: User | None = None) -> NoReturn:
    session.add(
        AuditLog(
            actor_user_id=actor.id if actor else None,
            action="OIDC_ACCOUNT_DENIED",
            resource_type="user",
            resource_id=subject[:100],
        )
    )
    await session.commit()
    raise HTTPException(status_code=403, detail="Compte inactif ou rattachement non autorisé")


def _audit_keycloak_state(session: AsyncSession, actor: User, action: str) -> None:
    session.add(
        AuditLog(
            actor_user_id=actor.id,
            action=action,
            resource_type="user",
            resource_id=str(actor.id),
        )
    )


async def _deny_disabled_account(session: AsyncSession, subject: str, checked_at: int) -> NoReturn:
    actor = await session.scalar(
        select(User)
        .where(User.oidc_subject == subject)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if actor is not None:
        if actor.keycloak_enabled:
            actor.keycloak_enabled = False
            _audit_keycloak_state(session, actor, "KEYCLOAK_ACCOUNT_DISABLED")
        actor.keycloak_disabled_at = max(checked_at, actor.keycloak_disabled_at or 0)
    await _deny_account(session, subject, actor)


def _token_issued_at(claims: dict[str, Any], client_id: str) -> int | None:
    issued_at = claims.get("iat")
    if claims.get("azp") == client_id and type(issued_at) is int and 0 < issued_at < 2**63:
        return issued_at
    return None


def _unit_claim(claims: dict[str, Any]) -> str | None:
    code = claims.get("sysgec_unit_code")
    return code if isinstance(code, str) and UNIT_CODE.fullmatch(code) else None


async def _role_ids(session: AsyncSession, roles: list[RoleCode]) -> list[UUID]:
    role_ids = list(await session.scalars(select(Role.id).where(Role.code.in_(roles))))
    if len(role_ids) != len(roles):
        raise HTTPException(status_code=503, detail="Référentiel des rôles indisponible")
    return role_ids


async def _provision_account(
    session: AsyncSession, claims: dict[str, Any], roles: list[RoleCode], client_id: str
) -> User:
    subject = claims["sub"]
    if (
        actor := await session.scalar(select(User).where(User.oidc_subject == subject))
    ) is not None:
        return actor

    issued_at = _token_issued_at(claims, client_id)
    unit_code = _unit_claim(claims)
    email = claims.get("email")
    if (
        issued_at is None
        or unit_code is None
        or not roles
        or not isinstance(email, str)
        or not email
        or len(email) > 320
        or len(subject) > 255
        or not subject
    ):
        await _deny_account(session, subject)

    unit_id = await session.scalar(
        select(OrganizationalUnit.id)
        .where(OrganizationalUnit.code == unit_code, OrganizationalUnit.is_active)
        .with_for_update()
    )
    if unit_id is None:
        await _deny_account(session, subject)
    # A parallel first request may have provisioned this subject while we waited for the unit.
    if (
        actor := await session.scalar(select(User).where(User.oidc_subject == subject))
    ) is not None:
        return actor
    email = email.strip().lower()
    if not email or await session.scalar(select(User.id).where(func.lower(User.email) == email)):
        await _deny_account(session, subject)

    role_ids = await _role_ids(session, roles)

    display_name = claims.get("name") or claims.get("preferred_username")
    if not isinstance(display_name, str) or not display_name.strip():
        display_name = email
    actor = User(
        oidc_subject=subject,
        email=email,
        display_name=display_name.strip()[:200],
        organizational_unit_id=unit_id,
        oidc_unit_iat=issued_at,
        oidc_roles_iat=issued_at,
    )
    try:
        session.add(actor)
        await session.flush()
        session.add_all(
            UserRoleScope(user_id=actor.id, role_id=role_id, organizational_unit_id=unit_id)
            for role_id in role_ids
        )
        session.add(
            AuditLog(
                actor_user_id=actor.id,
                action="OIDC_ACCOUNT_PROVISIONED",
                resource_type="user",
                resource_id=str(actor.id),
            )
        )
        await session.commit()
    except IntegrityError:
        await session.rollback()
        actor = await session.scalar(select(User).where(User.oidc_subject == subject))
        if actor is None:
            await _deny_account(session, subject)
    return actor


async def _synchronize_authorization(
    session: AsyncSession,
    actor: User,
    claims: dict[str, Any],
    roles: list[RoleCode],
    client_id: str,
    *,
    realm_roles: frozenset[str],
) -> User:
    subject = actor.oidc_subject
    # Serialize changes from simultaneous sessions of the same account.
    locked = await session.scalar(
        select(User)
        .where(User.id == actor.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if locked is None:
        await _deny_account(session, subject, locked)

    if locked.keycloak_disabled_at is not None:
        token_iat = claims.get("iat")
        if type(token_iat) is not int or token_iat <= locked.keycloak_disabled_at:
            await _deny_account(session, subject, locked)
    if not locked.keycloak_enabled:
        locked.keycloak_enabled = True
        _audit_keycloak_state(session, locked, "KEYCLOAK_ACCOUNT_REACTIVATED")
    if not locked.is_active:
        await _deny_account(session, subject, locked)

    issued_at = _token_issued_at(claims, client_id)
    has_unit_claim = "sysgec_unit_code" in claims
    last_issued_at = max(locked.oidc_unit_iat or 0, locked.oidc_roles_iat or 0)
    if issued_at is None:
        if not roles or last_issued_at or has_unit_claim or claims.get("azp") == client_id:
            await _deny_account(session, subject, locked)
        await session.commit()
        return locked

    previous_unit_id = locked.organizational_unit_id
    unit_id = previous_unit_id
    if has_unit_claim or locked.oidc_unit_iat is not None:
        unit_code = _unit_claim(claims)
        if unit_code is None:
            await _deny_account(session, subject, locked)
        unit_id = await session.scalar(
            select(OrganizationalUnit.id)
            .where(OrganizationalUnit.code == unit_code, OrganizationalUnit.is_active)
            .with_for_update(read=True)
        )
        if unit_id is None:
            await _deny_account(session, subject, locked)

    moved = unit_id != previous_unit_id
    scopes = (
        await session.execute(
            select(UserRoleScope, Role.code)
            .join(Role, Role.id == UserRoleScope.role_id)
            .where(UserRoleScope.user_id == locked.id)
        )
    ).all()
    granted_roles = set(roles)
    existing_at_unit = {role for scope, role in scopes if scope.organizational_unit_id == unit_id}
    missing_roles = granted_roles - existing_at_unit
    obsolete_scopes = [
        scope
        for scope, role in scopes
        if role not in granted_roles or (moved and scope.organizational_unit_id == previous_unit_id)
    ]
    previous_roles = {role for _, role in scopes}
    removed_roles = previous_roles - granted_roles
    # Even an old session may apply a confirmed withdrawal. It must never move
    # the account, grant a role, or erase a role absent only from its own JWT.
    if issued_at <= last_issued_at and (
        moved or missing_roles or removed_roles.intersection(realm_roles)
    ):
        await _deny_account(session, subject, locked)

    for scope in obsolete_scopes:
        await session.delete(scope)
    if missing_roles:
        role_ids = await _role_ids(session, sorted(missing_roles))
        session.add_all(
            UserRoleScope(user_id=locked.id, role_id=role_id, organizational_unit_id=unit_id)
            for role_id in role_ids
        )
    if moved:
        locked.organizational_unit_id = unit_id
        session.add(
            AuditLog(
                actor_user_id=locked.id,
                action="OIDC_UNIT_SYNCHRONIZED",
                resource_type="user",
                resource_id=str(locked.id),
                metadata_json=json.dumps(
                    {"previous_unit_id": str(previous_unit_id), "new_unit_id": str(unit_id)}
                ),
            )
        )
    if missing_roles or obsolete_scopes:
        session.add(
            AuditLog(
                actor_user_id=locked.id,
                action="OIDC_ROLE_SCOPES_SYNCHRONIZED",
                resource_type="user",
                resource_id=str(locked.id),
                metadata_json=json.dumps(
                    {"previous_roles": sorted(previous_roles), "roles": sorted(granted_roles)}
                ),
            )
        )
    if has_unit_claim:
        locked.oidc_unit_iat = max(locked.oidc_unit_iat or 0, issued_at)
    locked.oidc_roles_iat = max(locked.oidc_roles_iat or 0, issued_at)
    if removed_roles.difference(realm_roles):
        # A second token issued before the withdrawal cannot restore the role
        # if it is granted again later, even if that token was never used here.
        locked.oidc_roles_iat = max(locked.oidc_roles_iat, int(time()))
    if not roles:
        await _deny_account(session, subject, locked)
    await session.commit()
    return locked


async def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> UserContext:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token requis")
    if not settings.oidc_jwks_url or not settings.oidc_issuer_url:
        raise HTTPException(status_code=503, detail="OIDC non configuré")
    try:
        key = _jwks_client(settings.oidc_jwks_url).get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            key.key,
            algorithms=["RS256"],
            audience=settings.oidc_audience,
            issuer=settings.oidc_issuer_url,
            options={"require": ["sub", "iss", "aud"]},
        )
        checked_at = int(time())
        try:
            check = await check_keycloak_session(
                settings,
                credentials.credentials,
                claims["sub"],
                getattr(request.state, "keycloak_http_client", None),
                getattr(request.state, "keycloak_service_tokens", None),
            )
        except HTTPException:
            actor_id = await session.scalar(
                select(User.id).where(User.oidc_subject == claims["sub"])
            )
            session.add(
                AuditLog(
                    actor_user_id=actor_id,
                    action="KEYCLOAK_SESSION_CHECK_FAILED",
                    resource_type="user",
                    resource_id=claims["sub"][:100],
                )
            )
            await session.commit()
            raise
        if check.state == KeycloakSession.ACCOUNT_DISABLED:
            await _deny_disabled_account(session, claims["sub"], checked_at)
        if check.state == KeycloakSession.INACTIVE:
            raise HTTPException(status_code=401, detail="Session Keycloak expirée ou révoquée")
        realm_access = claims.get("realm_access")
        raw_roles = claims.get("roles") or (
            realm_access.get("roles") if isinstance(realm_access, dict) else None
        )
        if not isinstance(raw_roles, list):
            raw_roles = []
        roles = [
            role for role in RoleCode if role.value in raw_roles and role.value in check.realm_roles
        ]
        actor = await _provision_account(
            session, claims, roles, settings.oidc_provisioning_client_id
        )
        actor = await _synchronize_authorization(
            session,
            actor,
            claims,
            roles,
            settings.oidc_provisioning_client_id,
            realm_roles=check.realm_roles,
        )
        return UserContext(
            unit_ids=[actor.organizational_unit_id],
            subject=claims["sub"],
            email=claims.get("email"),
            display_name=claims.get("name") or claims.get("preferred_username"),
            roles=roles,
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        logger.warning("OIDC token validation failed: %s", type(exc).__name__)
        raise HTTPException(status_code=401, detail="Jeton OIDC invalide") from exc
