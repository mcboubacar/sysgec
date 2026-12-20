import logging
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db import get_session
from app.models import RoleCode, User
from app.schemas import UserContext

bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url)


async def current_user(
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
        realm_access = claims.get("realm_access", {})
        raw_roles = claims.get("roles", []) or realm_access.get("roles", [])
        roles = [role for role in raw_roles if role in {item.value for item in RoleCode}]
        actor = await session.scalar(
            select(User).where(User.oidc_subject == claims["sub"], User.is_active)
        )
        if not actor:
            raise HTTPException(status_code=403, detail="Compte inactif ou non provisionné")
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
