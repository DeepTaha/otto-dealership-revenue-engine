"""Shared fixtures for the test suite.

Strategy:
- One fresh in-memory SQLite database per test (function-scoped).
- The route handler and the test share the *same* AsyncSession via a
  dependency override on get_db, so the test can verify what the route wrote.
- JWT decoding is replaced with a controllable fake so we never need a real
  Auth0 token. Tests can swap who they're "logged in as" by mutating
  `fake_jwt`.
- The Auth0 Management API is replaced with FakeAuth0 — a deterministic
  in-memory stand-in that records every call and can be told to fail at
  specific phases.
"""

from __future__ import annotations

import os
from typing import Any

# Settings must be populated before any src.* import.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("AUTH0_DOMAIN", "test.us.auth0.com")
os.environ.setdefault("AUTH0_AUDIENCE", "https://api.test")
os.environ.setdefault("AUTH0_MGMT_CLIENT_ID", "test_client_id")
os.environ.setdefault("AUTH0_MGMT_CLIENT_SECRET", "test_client_secret")
os.environ.setdefault("AUTH0_ROLE_ID_ADMIN", "rol_admin")
os.environ.setdefault("AUTH0_ROLE_ID_EDITOR", "rol_editor")
os.environ.setdefault("AUTH0_ROLE_ID_VIEWER", "rol_viewer")
os.environ.setdefault("AUTH0_ROLE_ADMIN", "rol_admin")
os.environ.setdefault("AUTH0_ROLE_EDITOR", "rol_editor")
os.environ.setdefault("AUTH0_ROLE_VIEWER", "rol_viewer")
os.environ.setdefault("INTERNAL_SYNC_SECRET", "test-internal-secret")
os.environ.setdefault("CORS_ALLOWED_ORIGINS", "http://localhost:3000")
os.environ.setdefault("RETELL_API_KEY", "test-retell-key")

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy.dialects.postgresql import UUID  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.ext.compiler import compiles  # noqa: E402

# Teach SQLite how to render the Postgres UUID type. Must run before any
# table is created so it's safe to declare here at import time.
@compiles(UUID, "sqlite")  # type: ignore[misc]
def _uuid_to_varchar(type_, compiler, **kw):  # noqa: ARG001
    return "VARCHAR(36)"


import main  # noqa: E402
import src.db as src_db  # noqa: E402
import src.models as models  # noqa: E402
from src.auth.jwt import TokenPayload  # noqa: E402
from src.deps.auth import get_token_payload  # noqa: E402
from src.services.auth0_management import (  # noqa: E402
    Auth0ConflictError,
    Auth0Error,
    get_auth0_client,
)


# ---------------------------------------------------------------------------
# DB fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
async def engine():
    eng = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with eng.begin() as conn:
        await conn.run_sync(models.User.metadata.create_all)
    try:
        yield eng
    finally:
        await eng.dispose()


@pytest.fixture
async def db(engine) -> AsyncSession:
    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with SessionLocal() as session:
        yield session


# ---------------------------------------------------------------------------
# JWT bypass — tests mutate fake_jwt.payload to switch identity.
# ---------------------------------------------------------------------------


class FakeJwt:
    """Mutable JWT stand-in. Tests assign .payload to switch identity."""

    def __init__(self) -> None:
        self.payload: TokenPayload = TokenPayload(
            sub="auth0|nobody",
            permissions=[],
            exp=9_999_999_999,
            raw={},
        )

    def login_as(self, sub: str, *, permissions: list[str] | None = None) -> None:
        self.payload = TokenPayload(
            sub=sub,
            permissions=permissions or [],
            exp=9_999_999_999,
            raw={},
        )


@pytest.fixture
def fake_jwt() -> FakeJwt:
    return FakeJwt()


# ---------------------------------------------------------------------------
# FakeAuth0 — deterministic Management API stand-in.
# ---------------------------------------------------------------------------


class FakeAuth0:
    def __init__(self) -> None:
        self.created: list[str] = []
        self.deleted: list[str] = []
        self.assigned: list[tuple[str, str]] = []
        self.removed: list[tuple[str, str]] = []
        self.emailed: list[str] = []
        self.fail_at: str | None = None  # 'create' | 'assign' | 'email' | 'delete'
        self.conflict_on_create: bool = False

    async def create_user(self, email: str, name: str) -> dict[str, Any]:
        if self.conflict_on_create:
            raise Auth0ConflictError("user exists", status_code=409)
        if self.fail_at == "create":
            raise Auth0Error("create boom")
        sub = f"auth0|{email.split('@')[0]}"
        self.created.append(sub)
        return {"user_id": sub, "email": email, "name": name}

    async def assign_role(self, sub: str, role_id: str) -> None:
        if self.fail_at == "assign":
            raise Auth0Error("assign boom")
        self.assigned.append((sub, role_id))

    async def remove_role(self, sub: str, role_id: str) -> None:
        self.removed.append((sub, role_id))

    async def send_password_setup_email(self, sub: str) -> None:
        if self.fail_at == "email":
            raise Auth0Error("email boom")
        self.emailed.append(sub)

    async def delete_user(self, sub: str) -> None:
        if self.fail_at == "delete":
            raise Auth0Error("delete boom")
        self.deleted.append(sub)


@pytest.fixture
def fake_auth0() -> FakeAuth0:
    return FakeAuth0()


# ---------------------------------------------------------------------------
# App + client — wires the dependency overrides in.
# ---------------------------------------------------------------------------


@pytest.fixture
def app(db, fake_jwt: FakeJwt, fake_auth0: FakeAuth0):
    main.configure_role_map(admin="rol_admin", editor="rol_editor", viewer="rol_viewer")

    async def _get_db_override():
        yield db

    async def _get_token_payload_override():
        return fake_jwt.payload

    def _get_auth0_override():
        return fake_auth0

    main.app.dependency_overrides[src_db.get_db] = _get_db_override
    main.app.dependency_overrides[get_token_payload] = _get_token_payload_override
    main.app.dependency_overrides[get_auth0_client] = _get_auth0_override
    try:
        yield main.app
    finally:
        main.app.dependency_overrides.clear()


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": "Bearer fake"},
    ) as c:
        yield c


# ---------------------------------------------------------------------------
# Seeding helpers
# ---------------------------------------------------------------------------


@pytest.fixture
async def seed():
    """Returns a coroutine factory for inserting users, orgs, and memberships."""

    async def _seed(
        db: AsyncSession,
        *,
        users: list[dict] | None = None,
        orgs: list[dict] | None = None,
        memberships: list[dict] | None = None,
    ) -> dict[str, Any]:
        created_users: dict[str, models.User] = {}
        for u in users or []:
            user = models.User(
                auth0_sub=u["auth0_sub"],
                email=u["email"],
                display_name=u.get("display_name"),
                is_active=u.get("is_active", True),
            )
            db.add(user)
            await db.flush()
            created_users[u["auth0_sub"]] = user

        created_orgs: dict[str, models.Organisation] = {}
        for o in orgs or []:
            creator_sub = o["created_by_sub"]
            org = models.Organisation(
                name=o["name"],
                slug=o["slug"],
                created_by=created_users[creator_sub].id,
                is_active=o.get("is_active", True),
            )
            db.add(org)
            await db.flush()
            created_orgs[o["slug"]] = org

        for m in memberships or []:
            db.add(
                models.OrgMember(
                    user_id=created_users[m["user_sub"]].id,
                    org_id=created_orgs[m["org_slug"]].id,
                    role=m.get("role", "viewer"),
                    invited_by=created_users[m["invited_by_sub"]].id
                    if m.get("invited_by_sub")
                    else None,
                )
            )

        await db.commit()
        return {"users": created_users, "orgs": created_orgs}

    return _seed
