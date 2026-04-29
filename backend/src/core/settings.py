from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_ENV: str = "development"
    DATABASE_URL: str = Field(..., description="Async SQLAlchemy database URL")

    AUTH0_DOMAIN: str = Field(..., description="Auth0 tenant domain")
    AUTH0_AUDIENCE: str = Field(..., description="Auth0 API audience identifier")
    AUTH0_ALGORITHMS: str = "RS256"

    AUTH0_MGMT_CLIENT_ID: str = Field(..., description="Auth0 M2M client ID")
    AUTH0_MGMT_CLIENT_SECRET: str = Field(..., description="Auth0 M2M client secret")
    AUTH0_DB_CONNECTION: str = "Username-Password-Authentication"

    AUTH0_ROLE_ID_ADMIN: str = Field(..., description="Auth0 role ID for admin")
    AUTH0_ROLE_ID_EDITOR: str = Field(..., description="Auth0 role ID for editor")
    AUTH0_ROLE_ID_VIEWER: str = Field(..., description="Auth0 role ID for viewer")

    INTERNAL_SYNC_SECRET: str = Field(
        ...,
        description="Shared secret for Auth0 action /internal/sync",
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
