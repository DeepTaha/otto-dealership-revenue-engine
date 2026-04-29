import asyncio
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from src.core.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

TOKEN_EXPIRY_SKEW_SECONDS = 60


class Auth0Error(Exception):
    """Base error raised by the Auth0 Management API client."""

    def __init__(self, message: str, *, status_code: int | None = None, body: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class Auth0AuthError(Auth0Error):
    """Failed to obtain or use an Auth0 Management API token."""


class Auth0NotFoundError(Auth0Error):
    """Auth0 returned 404 for the requested resource."""


class Auth0ConflictError(Auth0Error):
    """Auth0 returned 409 (e.g. user already exists)."""


class Auth0ManagementClient:
    """Wrapper for the Auth0 Management API using the client-credentials flow.

    Caches the M2M access token until shortly before expiry and reuses a single
    httpx.AsyncClient for connection pooling.
    """

    def __init__(self) -> None:
        self.domain = settings.AUTH0_DOMAIN
        self.audience = f"https://{self.domain}/api/v2/"
        self._http: httpx.AsyncClient | None = None
        self._token: str | None = None
        self._token_expires_at: datetime | None = None
        self._token_lock = asyncio.Lock()

    async def aclose(self) -> None:
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    def _client(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(
                base_url=f"https://{self.domain}",
                timeout=httpx.Timeout(settings.AUTH0_HTTP_TIMEOUT_SECONDS),
            )
        return self._http

    async def _get_token(self) -> str:
        now = datetime.now(timezone.utc)
        if (
            self._token
            and self._token_expires_at
            and now < self._token_expires_at - timedelta(seconds=TOKEN_EXPIRY_SKEW_SECONDS)
        ):
            return self._token

        async with self._token_lock:
            now = datetime.now(timezone.utc)
            if (
                self._token
                and self._token_expires_at
                and now < self._token_expires_at - timedelta(seconds=TOKEN_EXPIRY_SKEW_SECONDS)
            ):
                return self._token

            try:
                response = await self._client().post(
                    "/oauth/token",
                    json={
                        "client_id": settings.AUTH0_MGMT_CLIENT_ID,
                        "client_secret": settings.AUTH0_MGMT_CLIENT_SECRET,
                        "audience": self.audience,
                        "grant_type": "client_credentials",
                    },
                )
            except httpx.HTTPError as exc:
                raise Auth0AuthError(f"Unable to reach Auth0 token endpoint: {exc}") from exc

            if response.status_code >= 400:
                raise Auth0AuthError(
                    "Auth0 token request failed",
                    status_code=response.status_code,
                    body=_safe_json(response),
                )

            data = response.json()
            access_token = data.get("access_token")
            expires_in = int(data.get("expires_in", 3600))
            if not access_token:
                raise Auth0AuthError("Auth0 token response missing access_token", body=data)

            self._token = access_token
            self._token_expires_at = now + timedelta(seconds=expires_in)
            return access_token

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        token = await self._get_token()
        headers = kwargs.pop("headers", {}) or {}
        headers.setdefault("Authorization", f"Bearer {token}")
        headers.setdefault("Content-Type", "application/json")
        try:
            response = await self._client().request(method, path, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise Auth0Error(f"Auth0 Management API request failed: {exc}") from exc

        if response.status_code == 401:
            self._token = None
            self._token_expires_at = None
            raise Auth0AuthError(
                "Auth0 rejected Management API token",
                status_code=401,
                body=_safe_json(response),
            )
        response.raise_for_status()
        return cast(str, response.json()["access_token"])

    async def create_user(self, email: str, name: str) -> dict[str, Any]:
        token = await self._get_token()
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"https://{self.domain}/api/v2/users",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "email": email,
                    "name": name,
                    "connection": settings.AUTH0_DB_CONNECTION,
                    "password": secrets.token_urlsafe(24),
                    "email_verified": False,
                    "verify_email": True,
                },
            )
        response.raise_for_status()
        return cast(dict[str, Any], response.json())
        if response.status_code == 404:
            raise Auth0NotFoundError(
                f"Auth0 resource not found: {method} {path}",
                status_code=404,
                body=_safe_json(response),
            )
        if response.status_code == 409:
            raise Auth0ConflictError(
                f"Auth0 resource conflict: {method} {path}",
                status_code=409,
                body=_safe_json(response),
            )
        if response.status_code >= 400:
            raise Auth0Error(
                f"Auth0 Management API error ({response.status_code})",
                status_code=response.status_code,
                body=_safe_json(response),
            )

        return response

    async def create_user(self, email: str, name: str) -> dict:
        response = await self._request(
            "POST",
            "/api/v2/users",
            json={
                "email": email,
                "name": name,
                "connection": settings.AUTH0_DB_CONNECTION,
                "password": secrets.token_urlsafe(24),
                "email_verified": False,
                "verify_email": False,
            },
        )
        return response.json()

    async def assign_role(self, auth0_sub: str, role_id: str) -> None:
        await self._request(
            "POST",
            f"/api/v2/users/{auth0_sub}/roles",
            json={"roles": [role_id]},
        )

    async def remove_role(self, auth0_sub: str, role_id: str) -> None:
        await self._request(
            "DELETE",
            f"/api/v2/users/{auth0_sub}/roles",
            json={"roles": [role_id]},
        )

    async def send_password_setup_email(self, auth0_sub: str) -> None:
        await self._request(
            "POST",
            "/api/v2/jobs/verification-email",
            json={"user_id": auth0_sub},
        )

    async def delete_user(self, auth0_sub: str) -> None:
        await self._request("DELETE", f"/api/v2/users/{auth0_sub}")


def _safe_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return response.text


_client_singleton: Auth0ManagementClient | None = None


def get_auth0_client() -> Auth0ManagementClient:
    """FastAPI dependency — returns the process-wide Auth0 client singleton."""
    global _client_singleton
    if _client_singleton is None:
        _client_singleton = Auth0ManagementClient()
    return _client_singleton


async def shutdown_auth0_client() -> None:
    global _client_singleton
    if _client_singleton is not None:
        await _client_singleton.aclose()
        _client_singleton = None
