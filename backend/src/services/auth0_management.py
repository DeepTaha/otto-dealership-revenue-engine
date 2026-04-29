import secrets
from typing import Any, cast

import httpx

from src.core.settings import get_settings

settings = get_settings()


class Auth0ManagementClient:
    """Wrapper for Auth0 Management API via client credentials flow."""

    def __init__(self) -> None:
        self.domain = settings.AUTH0_DOMAIN
        self.audience = f"https://{self.domain}/api/v2/"

    async def _get_token(self) -> str:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"https://{self.domain}/oauth/token",
                json={
                    "client_id": settings.AUTH0_MGMT_CLIENT_ID,
                    "client_secret": settings.AUTH0_MGMT_CLIENT_SECRET,
                    "audience": self.audience,
                    "grant_type": "client_credentials",
                },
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

    async def assign_role(self, auth0_sub: str, role_id: str) -> None:
        token = await self._get_token()
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"https://{self.domain}/api/v2/users/{auth0_sub}/roles",
                headers={"Authorization": f"Bearer {token}"},
                json={"roles": [role_id]},
            )
        response.raise_for_status()

    async def send_password_setup_email(self, auth0_sub: str) -> None:
        token = await self._get_token()
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"https://{self.domain}/api/v2/jobs/verification-email",
                headers={"Authorization": f"Bearer {token}"},
                json={"user_id": auth0_sub},
            )
        response.raise_for_status()

    async def delete_user(self, auth0_sub: str) -> None:
        token = await self._get_token()
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.delete(
                f"https://{self.domain}/api/v2/users/{auth0_sub}",
                headers={"Authorization": f"Bearer {token}"},
            )
        response.raise_for_status()


def get_auth0_client() -> Auth0ManagementClient:
    return Auth0ManagementClient()
