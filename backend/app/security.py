import logging
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings
from app.models import RoleCode
from app.schemas import UserContext

bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url)


async def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    settings: Settings = Depends(get_settings),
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
        return UserContext(
            subject=claims["sub"],
            email=claims.get("email"),
            display_name=claims.get("name") or claims.get("preferred_username"),
            roles=roles,
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        logger.warning("OIDC token validation failed: %s", type(exc).__name__)
        raise HTTPException(status_code=401, detail="Jeton OIDC invalide") from exc
