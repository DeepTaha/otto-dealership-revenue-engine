"""Org-based access control tests.

Coverage:
  TestSuperAdmin   — can switch to orgs without membership, read any org's data
  TestNormalUser   — cannot cross org boundaries
  TestMissingOrgId — 400 when no org identifier is supplied
  TestInvalidOrgId — 400/403/404 for malformed or non-existent org ids
"""
from __future__ import annotations

import uuid

import pytest

from src.auth.jwt import TokenPayload

ROLES_CLAIM = "http://localhost:5173/roles"


def _super_admin_payload(sub: str) -> TokenPayload:
    return TokenPayload(
        sub=sub,
        permissions=[],
        exp=9_999_999_999,
        raw={ROLES_CLAIM: ["super_admin"]},
    )


# ---------------------------------------------------------------------------
# Shared world fixture
# ---------------------------------------------------------------------------


@pytest.fixture
async def two_org_world(db, seed):
    """Seed two orgs with distinct members plus an unmembered super admin user."""
    return await seed(
        db,
        users=[
            {"auth0_sub": "auth0|alice", "email": "alice@acme.io", "display_name": "Alice"},
            {"auth0_sub": "auth0|bob",   "email": "bob@beta.io",   "display_name": "Bob"},
            {"auth0_sub": "auth0|carol", "email": "carol@acme.io", "display_name": "Carol"},
            {"auth0_sub": "auth0|sa",    "email": "sa@otto.io",    "display_name": "Super Admin"},
        ],
        orgs=[
            {"name": "Acme", "slug": "acme", "created_by_sub": "auth0|alice"},
            {"name": "Beta", "slug": "beta", "created_by_sub": "auth0|bob"},
        ],
        memberships=[
            {"user_sub": "auth0|alice", "org_slug": "acme", "role": "admin"},
            {"user_sub": "auth0|bob",   "org_slug": "beta", "role": "admin"},
            {"user_sub": "auth0|carol", "org_slug": "acme", "role": "viewer"},
            # sa has no membership — gets access via super_admin role in token
        ],
    )


# ---------------------------------------------------------------------------
# TestSuperAdmin
# ---------------------------------------------------------------------------


class TestSuperAdmin:
    async def test_can_switch_to_org_without_membership(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        beta_id = str(two_org_world["orgs"]["beta"].id)

        r = await client.post("/auth/switch-org", json={"org_id": beta_id})

        assert r.status_code == 200
        assert str(r.json()["org_id"]) == beta_id

    async def test_switch_org_sets_cookie(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        acme_id = str(two_org_world["orgs"]["acme"].id)

        r = await client.post("/auth/switch-org", json={"org_id": acme_id})

        assert r.status_code == 200
        assert "org_id" in r.cookies

    async def test_can_read_members_of_org_they_are_not_in(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        beta_id = str(two_org_world["orgs"]["beta"].id)

        r = await client.get("/users", headers={"X-Org-Id": beta_id})

        assert r.status_code == 200
        emails = {m["email"] for m in r.json()}
        assert "bob@beta.io" in emails
        assert "alice@acme.io" not in emails  # no cross-org leakage

    async def test_can_switch_between_multiple_orgs(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        acme_id = str(two_org_world["orgs"]["acme"].id)
        beta_id = str(two_org_world["orgs"]["beta"].id)

        r = await client.post("/auth/switch-org", json={"org_id": acme_id})
        assert r.status_code == 200

        r = await client.post("/auth/switch-org", json={"org_id": beta_id})
        assert r.status_code == 200

    async def test_can_list_all_organisations(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")

        r = await client.get("/organisations")

        assert r.status_code == 200
        names = {o["name"] for o in r.json()}
        assert "Acme" in names
        assert "Beta" in names


# ---------------------------------------------------------------------------
# TestNormalUser
# ---------------------------------------------------------------------------


class TestNormalUser:
    async def test_cannot_switch_to_foreign_org(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        beta_id = str(two_org_world["orgs"]["beta"].id)

        r = await client.post("/auth/switch-org", json={"org_id": beta_id})

        assert r.status_code == 403

    async def test_can_switch_to_own_org(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)

        r = await client.post("/auth/switch-org", json={"org_id": acme_id})

        assert r.status_code == 200
        assert str(r.json()["org_id"]) == acme_id

    async def test_cannot_read_foreign_org_members(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        beta_id = str(two_org_world["orgs"]["beta"].id)

        r = await client.get("/users", headers={"X-Org-Id": beta_id})

        assert r.status_code == 403

    async def test_can_read_own_org_members(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)

        r = await client.get("/users", headers={"X-Org-Id": acme_id})

        assert r.status_code == 200
        emails = {m["email"] for m in r.json()}
        assert "alice@acme.io" in emails
        assert "carol@acme.io" in emails

    async def test_response_contains_only_own_org_data(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)

        r = await client.get("/users", headers={"X-Org-Id": acme_id})

        assert r.status_code == 200
        emails = {m["email"] for m in r.json()}
        assert "bob@beta.io" not in emails  # bob belongs to beta, not acme

    async def test_normal_user_cannot_list_all_organisations(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")

        r = await client.get("/organisations")

        assert r.status_code == 403


# ---------------------------------------------------------------------------
# TestMissingOrgId
# ---------------------------------------------------------------------------


class TestMissingOrgId:
    async def test_no_org_id_on_users_endpoint_returns_400(self, client, db, seed, fake_jwt):
        await seed(
            db,
            users=[{"auth0_sub": "auth0|alice", "email": "alice@x.io", "display_name": "Alice"}],
        )
        fake_jwt.login_as("auth0|alice")

        r = await client.get("/users")  # no X-Org-Id, no cookie

        assert r.status_code == 400
        assert "Organisation not selected" in r.json()["detail"]

    async def test_no_org_id_on_org_current_returns_400(self, client, db, seed, fake_jwt):
        await seed(
            db,
            users=[{"auth0_sub": "auth0|alice", "email": "alice@x.io", "display_name": "Alice"}],
        )
        fake_jwt.login_as("auth0|alice")

        r = await client.get("/orgs/current")

        assert r.status_code == 400
        assert "Organisation not selected" in r.json()["detail"]

    async def test_missing_org_body_on_switch_returns_422(self, client, db, seed, fake_jwt):
        await seed(
            db,
            users=[{"auth0_sub": "auth0|alice", "email": "alice@x.io", "display_name": "Alice"}],
        )
        fake_jwt.login_as("auth0|alice")

        r = await client.post("/auth/switch-org", json={})

        assert r.status_code == 422


# ---------------------------------------------------------------------------
# TestInvalidOrgId
# ---------------------------------------------------------------------------


class TestInvalidOrgId:
    async def test_nonexistent_uuid_returns_403(self, client, db, seed, fake_jwt):
        await seed(
            db,
            users=[{"auth0_sub": "auth0|alice", "email": "alice@x.io", "display_name": "Alice"}],
        )
        fake_jwt.login_as("auth0|alice")
        ghost_id = str(uuid.uuid4())

        r = await client.get("/users", headers={"X-Org-Id": ghost_id})

        assert r.status_code == 403
        assert "Organisation not found" in r.json()["detail"]

    async def test_malformed_uuid_returns_400(self, client, db, seed, fake_jwt):
        await seed(
            db,
            users=[{"auth0_sub": "auth0|alice", "email": "alice@x.io", "display_name": "Alice"}],
        )
        fake_jwt.login_as("auth0|alice")

        r = await client.get("/users", headers={"X-Org-Id": "not-a-valid-uuid"})

        assert r.status_code == 400

    async def test_switch_to_nonexistent_org_returns_404(self, client, db, seed, fake_jwt):
        await seed(
            db,
            users=[{"auth0_sub": "auth0|alice", "email": "alice@x.io", "display_name": "Alice"}],
        )
        fake_jwt.login_as("auth0|alice")
        ghost_id = str(uuid.uuid4())

        r = await client.post("/auth/switch-org", json={"org_id": ghost_id})

        assert r.status_code == 404

    async def test_switch_to_disabled_org_returns_403(self, client, db, seed, fake_jwt):
        state = await seed(
            db,
            users=[{"auth0_sub": "auth0|alice", "email": "alice@x.io", "display_name": "Alice"}],
            orgs=[
                {
                    "name": "Dead Org",
                    "slug": "dead",
                    "created_by_sub": "auth0|alice",
                    "is_active": False,
                }
            ],
            memberships=[{"user_sub": "auth0|alice", "org_slug": "dead", "role": "admin"}],
        )
        fake_jwt.login_as("auth0|alice")
        dead_id = str(state["orgs"]["dead"].id)

        r = await client.post("/auth/switch-org", json={"org_id": dead_id})

        assert r.status_code == 403
        assert "disabled" in r.json()["detail"]
