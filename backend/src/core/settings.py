from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    DATABASE_URL: str = Field(..., description="Async SQLAlchemy database URL")

    AUTH0_DOMAIN: str = Field(..., description="Auth0 tenant domain")
    AUTH0_AUDIENCE: str = Field(..., description="Auth0 API audience identifier")
    AUTH0_ALGORITHMS: str = "RS256"

    AUTH0_MGMT_CLIENT_ID: str = Field(..., description="Auth0 M2M client ID")
    AUTH0_MGMT_CLIENT_SECRET: str = Field(..., description="Auth0 M2M client secret")
    AUTH0_DB_CONNECTION: str = "Username-Password-Authentication"

    AUTH0_ROLE_ADMIN: str = Field(
        ...,
        min_length=1,
        description="Auth0 role ID for admin (rol_xxx)",
    )
    AUTH0_ROLE_EDITOR: str = Field(
        ...,
        min_length=1,
        description="Auth0 role ID for editor (rol_xxx)",
    )
    AUTH0_ROLE_VIEWER: str = Field(
        ...,
        min_length=1,
        description="Auth0 role ID for viewer (rol_xxx)",
    )
    AUTH0_ROLE_SUPER_ADMIN: str = Field(
        default="",
        description=("Auth0 role ID for super admin (rol_xxx). Assign in Auth0 dashboard only."),
    )

    AUTH0_ROLES_CLAIM: str = Field(
        default="http://localhost:5173/roles",
        description="Custom claim namespace injected by the Post Login Action",
    )
    AUTH0_SUPER_ADMIN_ROLE_NAME: str = Field(
        default="super_admin",
        description=(
            "Role name that grants super admin access, as it appears inside the roles claim"
        ),
    )

    INTERNAL_SYNC_SECRET: str = Field(
        ...,
        description="Shared secret for Auth0 action /internal/sync",
    )
    RETELL_API_KEY: str = Field(
        default="",
        description="Retell API key used for API calls and webhook signature verification",
    )
    RETELL_SIGNATURE_TOLERANCE_SECONDS: int = Field(
        default=300,
        description="Allowed Retell webhook signature clock skew in seconds",
    )

    AUTH0_AUTOCREATE_USERS: bool = Field(
        default=False,
        description=(
            "If true, get_principal auto-provisions a User row on first login when the "
            "token has an email claim. If false, missing users yield 404."
        ),
    )

    ACCESS_TOKEN_TTL_SECONDS: int = 86400
    AUTH0_HTTP_TIMEOUT_SECONDS: float = 15.0

    CORS_ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ALLOWED_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
