from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import httpx
import jwt
from fastapi import HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from src.core.settings import get_settings

bearer_scheme = HTTPBearer(auto_error=True)
settings = get_settings()


@dataclass
class TokenPayload:
    sub: str
    permissions: list[str]
    exp: int
    raw: dict[str, Any]


class JwksCache:
    def __init__(self, ttl_seconds: int = 3600) -> None:
        self._ttl_seconds = ttl_seconds
        self._cached_keys: dict[str, Any] | None = None
        self._expires_at: datetime | None = None

    async def get_signing_key(self, token: str) -> Any:
        keys = await self._get_keys()
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        if not kid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token header",
            )
        key = next((k for k in keys.get("keys", []) if k.get("kid") == kid), None)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Signing key not found",
            )
        return jwt.algorithms.RSAAlgorithm.from_jwk(key)

    async def _get_keys(self) -> dict[str, Any]:
        now = datetime.now(UTC)
        if (
            self._cached_keys is not None
            and self._expires_at is not None
            and now < self._expires_at
        ):
            return self._cached_keys

        jwks_url = f"https://{settings.AUTH0_DOMAIN}/.well-known/jwks.json"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(jwks_url)
            response.raise_for_status()
            self._cached_keys = cast(dict[str, Any], response.json())
            self._expires_at = now + timedelta(seconds=self._ttl_seconds)
            return self._cached_keys
        except httpx.HTTPError as exc:
            if self._cached_keys is not None:
                return self._cached_keys
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to fetch JWKS",
            ) from exc


jwks_cache = JwksCache()


async def decode_access_token(credentials: HTTPAuthorizationCredentials) -> TokenPayload:
    token = credentials.credentials
    try:
        signing_key = await jwks_cache.get_signing_key(token)
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=[settings.AUTH0_ALGORITHMS],
            audience=settings.AUTH0_AUDIENCE,
            issuer=f"https://{settings.AUTH0_DOMAIN}/",
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        ) from exc

    return TokenPayload(
        sub=payload.get("sub", ""),
        permissions=payload.get("permissions", []),
        exp=payload.get("exp", 0),
        raw=payload,
    )
