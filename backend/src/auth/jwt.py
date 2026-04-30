"""Auth0 RS256 JWT verification using python-jose + remote JWKS."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import httpx
from fastapi import HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt
from jose.exceptions import (
    ExpiredSignatureError,
    JWTClaimsError,
    JWTError,
)

from src.core.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

ALGORITHMS = ["RS256"]
JWKS_TTL_SECONDS = 3600
JWKS_FETCH_TIMEOUT_SECONDS = 10.0
JWKS_FETCH_RETRIES = 3
JWKS_FETCH_BACKOFF_SECONDS = 0.5

bearer_scheme = HTTPBearer(auto_error=True)


@dataclass(frozen=True)
class TokenPayload:
    """Validated, decoded Auth0 access token claims."""

    sub: str
    permissions: list[str]
    exp: int
    raw: dict[str, Any]
    gty: str | None = None
    scope: str = ""

    @property
    def scopes(self) -> list[str]:
        """Auth0 emits `scope` as a space-delimited string for M2M tokens."""
        return self.scope.split() if self.scope else []

    @property
    def roles(self) -> list[str]:
        """Auth0 roles list injected by the Post Login Action custom claim."""
        return self.raw.get(settings.AUTH0_ROLES_CLAIM, []) or []

    @property
    def is_m2m(self) -> bool:
        """True for Auth0 client_credentials (machine-to-machine) tokens.

        Auth0 sets `gty=client-credentials` on M2M tokens and uses
        `<client_id>@clients` for the sub. Either signal is sufficient; we
        check both because some custom flows omit `gty`.
        """
        return self.gty == "client-credentials" or self.sub.endswith("@clients")


def _credentials_error(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


class JwksClient:
    """Fetches and caches the Auth0 JWKS document.

    Caches keys for `ttl_seconds`, refreshes lazily, and serves the *stale*
    cache if a refresh attempt fails — per the architecture's outage-resilience
    requirement (§8): never crash live traffic on a transient JWKS failure.
    """

    def __init__(self, jwks_url: str, *, ttl_seconds: int = JWKS_TTL_SECONDS) -> None:
        self._jwks_url = jwks_url
        self._ttl_seconds = ttl_seconds
        self._cached: dict[str, Any] | None = None
        self._expires_at: datetime | None = None
        self._lock = asyncio.Lock()

    async def get_signing_key(self, token: str) -> Any:
        """Get signing key for a specific token (legacy method for compatibility)."""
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
        """Get keys with fallback to stale cache (legacy method)."""
        now = datetime.now(UTC)
        if (
            self._cached is not None
            and self._expires_at is not None
            and now < self._expires_at
        ):
            return self._cached

        try:
            return await self._refresh()
        except httpx.HTTPError as exc:
            if self._cached is not None:
                return self._cached
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to fetch JWKS",
            ) from exc

    async def get_jwks(self) -> dict[str, Any]:
        """Get JWKS with robust retry logic and thread safety."""
        now = datetime.now(UTC)
        if self._cached is not None and self._expires_at and now < self._expires_at:
            return self._cached

        async with self._lock:
            now = datetime.now(UTC)
            if self._cached is not None and self._expires_at and now < self._expires_at:
                return self._cached
            return await self._refresh()

    async def prefetch(self) -> None:
        """Force-load JWKS at startup so misconfiguration fails fast."""
        async with self._lock:
            await self._refresh()

    async def _refresh(self) -> dict[str, Any]:
        """Refresh JWKS with retry logic and exponential backoff."""
        last_exc: Exception | None = None
        for attempt in range(1, JWKS_FETCH_RETRIES + 1):
            try:
                async with httpx.AsyncClient(timeout=JWKS_FETCH_TIMEOUT_SECONDS) as client:
                    response = await client.get(self._jwks_url)
                response.raise_for_status()
                keys = response.json()
                if "keys" not in keys:
                    raise ValueError("JWKS response missing 'keys' array")
                self._cached = keys
                self._expires_at = datetime.now(UTC) + timedelta(seconds=self._ttl_seconds)
                logger.warning(
                    "JWKS refreshed from %s: %d key(s) cached (attempt %d)",
                    self._jwks_url,
                    len(keys.get("keys", [])),
                    attempt,
                )
                return keys
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                logger.warning(
                    "JWKS fetch attempt %d/%d failed: %s",
                    attempt,
                    JWKS_FETCH_RETRIES,
                    exc,
                )
                if attempt < JWKS_FETCH_RETRIES:
                    await asyncio.sleep(JWKS_FETCH_BACKOFF_SECONDS * (2 ** (attempt - 1)))

        if self._cached is not None:
            logger.warning("All JWKS refresh attempts failed (%s) — serving stale cache", last_exc)
            return self._cached
        logger.error("JWKS fetch failed after %d attempts: %s", JWKS_FETCH_RETRIES, last_exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity provider keys unavailable",
        ) from last_exc

    def find_signing_key(self, jwks: dict[str, Any], kid: str) -> dict[str, Any]:
        """Find and format signing key from JWKS."""
        for key in jwks.get("keys", []):
            if key.get("kid") == kid and key.get("kty") == "RSA":
                return {
                    "kty": key["kty"],
                    "kid": key["kid"],
                    "use": key.get("use", "sig"),
                    "n": key["n"],
                    "e": key["e"],
                }
        raise _credentials_error("Signing key not found in JWKS for token's kid")


_jwks_url = f"https://{settings.AUTH0_DOMAIN}/.well-known/jwks.json"
_issuer = f"https://{settings.AUTH0_DOMAIN}/"
jwks_client = JwksClient(_jwks_url)


async def decode_access_token(credentials: HTTPAuthorizationCredentials) -> TokenPayload:
    """Verify an Auth0 RS256 JWT against the cached JWKS and return its claims.

    Raises 401 with a specific detail for each failure mode so clients can
    distinguish between expired tokens, audience mismatch, etc.
    """
    if credentials is None or not credentials.credentials:
        raise _credentials_error("Missing bearer token")

    token = credentials.credentials

    try:
        unverified_header = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise _credentials_error("Malformed token header") from exc

    if unverified_header.get("alg") != "RS256":
        raise _credentials_error("Unsupported token algorithm; expected RS256")

    kid = unverified_header.get("kid")
    if not kid:
        raise _credentials_error("Token header missing 'kid'")

    jwks = await jwks_client.get_jwks()
    rsa_key = jwks_client.find_signing_key(jwks, kid)

    try:
        payload = jwt.decode(
            token,
            rsa_key,
            algorithms=ALGORITHMS,
            audience=settings.AUTH0_AUDIENCE,
            issuer=_issuer,
        )
    except ExpiredSignatureError as exc:
        raise _credentials_error("Token expired") from exc
    except JWTClaimsError as exc:
        raise _credentials_error(f"Invalid token claims: {exc}") from exc
    except JWTError as exc:
        raise _credentials_error("Invalid token signature") from exc

    sub = payload.get("sub")
    if not sub:
        raise _credentials_error("Token missing 'sub' claim")

    return TokenPayload(
        sub=sub,
        permissions=payload.get("permissions", []) or [],
        exp=int(payload.get("exp", 0)),
        raw=payload,
        gty=payload.get("gty"),
        scope=payload.get("scope", "") or "",
    )
