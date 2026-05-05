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

    async def test_can_rename_any_organisation(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        beta_id = str(two_org_world["orgs"]["beta"].id)

        r = await client.patch(f"/organisations/{beta_id}", json={"name": "Beta Renamed"})

        assert r.status_code == 200
        assert r.json()["name"] == "Beta Renamed"

    async def test_can_disable_any_organisation(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        beta_id = str(two_org_world["orgs"]["beta"].id)

        r = await client.delete(f"/organisations/{beta_id}")
        assert r.status_code == 204

        # Disabled org → 403 from get_current_org on subsequent requests
        r = await client.get("/orgs/current", headers={"X-Org-Id": beta_id})
        assert r.status_code == 403

    async def test_can_reenable_disabled_organisation(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        beta_id = str(two_org_world["orgs"]["beta"].id)

        await client.delete(f"/organisations/{beta_id}")
        r = await client.patch(f"/organisations/{beta_id}", json={"is_active": True})

        assert r.status_code == 200
        assert r.json()["is_active"] is True

    async def test_patch_unknown_org_returns_404(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        missing = str(uuid.uuid4())

        r = await client.patch(f"/organisations/{missing}", json={"name": "Ghost"})

        assert r.status_code == 404

    async def test_delete_unknown_org_returns_404(self, client, fake_jwt, two_org_world):
        fake_jwt.payload = _super_admin_payload("auth0|sa")
        missing = str(uuid.uuid4())

        r = await client.delete(f"/organisations/{missing}")

        assert r.status_code == 404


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

    async def test_normal_user_cannot_patch_organisation_by_id(self, client, fake_jwt, two_org_world):
        # Alice is admin of acme but the by-id PATCH is super-admin-only.
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)

        r = await client.patch(f"/organisations/{acme_id}", json={"name": "Hijacked"})

        assert r.status_code == 403

    async def test_normal_user_cannot_delete_organisation(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)

        r = await client.delete(f"/organisations/{acme_id}")

        assert r.status_code == 403


# ---------------------------------------------------------------------------
# TestOrgAdminUserManagement
#
# Verifies the rule: an admin of org A can create/view/edit/delete users only
# within org A. Cross-org attempts must fail with 403 (foreign-org membership)
# or 404 (target user not a member of the active org).
# ---------------------------------------------------------------------------


class TestOrgAdminUserManagement:
    async def test_acme_admin_can_invite_into_acme(
        self, client, fake_jwt, two_org_world, fake_auth0
    ):
        fake_jwt.login_as("auth0|alice")  # admin of acme
        acme_id = str(two_org_world["orgs"]["acme"].id)

        r = await client.post(
            "/users",
            headers={"X-Org-Id": acme_id},
            json={"email": "new.hire@acme.io", "display_name": "New Hire", "role": "viewer"},
        )

        assert r.status_code == 201
        assert r.json()["email"] == "new.hire@acme.io"

    async def test_acme_admin_cannot_invite_into_beta(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")  # admin of acme, not beta
        beta_id = str(two_org_world["orgs"]["beta"].id)

        r = await client.post(
            "/users",
            headers={"X-Org-Id": beta_id},
            json={"email": "intruder@acme.io", "display_name": "Intruder", "role": "admin"},
        )

        assert r.status_code == 403

    async def test_viewer_cannot_invite_in_own_org(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|carol")  # viewer of acme
        acme_id = str(two_org_world["orgs"]["acme"].id)

        r = await client.post(
            "/users",
            headers={"X-Org-Id": acme_id},
            json={"email": "x@acme.io", "display_name": "X", "role": "viewer"},
        )

        assert r.status_code == 403
        assert "Requires role" in r.json()["detail"]

    async def test_acme_admin_can_edit_acme_member(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)
        carol_id = str(two_org_world["users"]["auth0|carol"].id)

        r = await client.patch(
            f"/users/{carol_id}",
            headers={"X-Org-Id": acme_id},
            json={"role": "editor"},
        )

        assert r.status_code == 200
        assert r.json()["role"] == "editor"

    async def test_acme_admin_cannot_edit_beta_member(self, client, fake_jwt, two_org_world):
        # Alice is admin of acme. Bob belongs to beta. Acting through acme
        # (X-Org-Id=acme), the target user is not a member here → 404.
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)
        bob_id = str(two_org_world["users"]["auth0|bob"].id)

        r = await client.patch(
            f"/users/{bob_id}",
            headers={"X-Org-Id": acme_id},
            json={"role": "viewer"},
        )

        assert r.status_code == 404
        assert "not found in this organisation" in r.json()["detail"]

    async def test_acme_admin_cannot_edit_beta_member_via_foreign_org_header(
        self, client, fake_jwt, two_org_world
    ):
        # Same intent, different attack: try to switch into beta directly.
        # Alice has no membership in beta → 403 from get_org_member.
        fake_jwt.login_as("auth0|alice")
        beta_id = str(two_org_world["orgs"]["beta"].id)
        bob_id = str(two_org_world["users"]["auth0|bob"].id)

        r = await client.patch(
            f"/users/{bob_id}",
            headers={"X-Org-Id": beta_id},
            json={"role": "viewer"},
        )

        assert r.status_code == 403

    async def test_acme_admin_can_delete_acme_member(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)
        carol_id = str(two_org_world["users"]["auth0|carol"].id)

        r = await client.delete(f"/users/{carol_id}", headers={"X-Org-Id": acme_id})

        assert r.status_code == 204

    async def test_acme_admin_cannot_delete_beta_member(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")
        acme_id = str(two_org_world["orgs"]["acme"].id)
        bob_id = str(two_org_world["users"]["auth0|bob"].id)

        r = await client.delete(f"/users/{bob_id}", headers={"X-Org-Id": acme_id})

        assert r.status_code == 404


# ---------------------------------------------------------------------------
# TestSlugBasedUserManagement
#
# Verifies the same rule via slug-based routes /orgs/{org_slug}/users[...]:
# admin manages users only within their own org. require_org_role binds
# membership to the {org_slug} path, so cross-org attempts cannot bypass.
# ---------------------------------------------------------------------------


class TestSlugBasedUserManagement:
    async def test_acme_admin_can_list_via_slug(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")  # admin of acme

        r = await client.get("/orgs/acme/users")

        assert r.status_code == 200
        emails = {m["email"] for m in r.json()}
        assert "alice@acme.io" in emails
        assert "carol@acme.io" in emails
        assert "bob@beta.io" not in emails

    async def test_acme_admin_cannot_list_beta_via_slug(
        self, client, fake_jwt, two_org_world
    ):
        fake_jwt.login_as("auth0|alice")

        r = await client.get("/orgs/beta/users")

        assert r.status_code == 403
        assert "Not a member" in r.json()["detail"]

    async def test_super_admin_can_list_any_org_via_slug(
        self, client, fake_jwt, two_org_world
    ):
        fake_jwt.payload = _super_admin_payload("auth0|sa")

        r = await client.get("/orgs/beta/users")

        assert r.status_code == 200

    async def test_acme_admin_can_invite_via_slug(
        self, client, fake_jwt, two_org_world, fake_auth0
    ):
        fake_jwt.login_as("auth0|alice")

        r = await client.post(
            "/orgs/acme/users",
            json={"email": "new@acme.io", "display_name": "New", "role": "viewer"},
        )

        assert r.status_code == 201

    async def test_acme_admin_cannot_invite_into_beta_via_slug(
        self, client, fake_jwt, two_org_world
    ):
        fake_jwt.login_as("auth0|alice")

        r = await client.post(
            "/orgs/beta/users",
            json={"email": "intruder@x.io", "display_name": "X", "role": "admin"},
        )

        assert r.status_code == 403

    async def test_viewer_cannot_invite_via_slug(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|carol")  # viewer of acme

        r = await client.post(
            "/orgs/acme/users",
            json={"email": "x@acme.io", "display_name": "X", "role": "viewer"},
        )

        assert r.status_code == 403
        assert "Requires role" in r.json()["detail"]

    async def test_acme_admin_can_patch_acme_member_via_slug(
        self, client, fake_jwt, two_org_world
    ):
        fake_jwt.login_as("auth0|alice")
        carol_id = str(two_org_world["users"]["auth0|carol"].id)

        r = await client.patch(
            f"/orgs/acme/users/{carol_id}",
            json={"role": "editor"},
        )

        assert r.status_code == 200
        assert r.json()["role"] == "editor"

    async def test_acme_admin_cannot_patch_beta_member_via_slug(
        self, client, fake_jwt, two_org_world
    ):
        fake_jwt.login_as("auth0|alice")
        bob_id = str(two_org_world["users"]["auth0|bob"].id)

        r = await client.patch(
            f"/orgs/beta/users/{bob_id}",
            json={"role": "viewer"},
        )

        assert r.status_code == 403

    async def test_acme_admin_can_delete_acme_member_via_slug(
        self, client, fake_jwt, two_org_world
    ):
        fake_jwt.login_as("auth0|alice")
        carol_id = str(two_org_world["users"]["auth0|carol"].id)

        r = await client.delete(f"/orgs/acme/users/{carol_id}")

        assert r.status_code == 204

    async def test_acme_admin_cannot_delete_beta_member_via_slug(
        self, client, fake_jwt, two_org_world
    ):
        fake_jwt.login_as("auth0|alice")
        bob_id = str(two_org_world["users"]["auth0|bob"].id)

        r = await client.delete(f"/orgs/beta/users/{bob_id}")

        assert r.status_code == 403

    async def test_unknown_slug_returns_404(self, client, fake_jwt, two_org_world):
        fake_jwt.login_as("auth0|alice")

        r = await client.get("/orgs/ghost/users")

        assert r.status_code == 404

    async def test_super_admin_excluded_from_org_user_listing(
        self, client, db, seed, fake_jwt
    ):
        """Even if a super admin has an OrgMember row (data drift / legacy
        backfill), they must not appear in any org's user listing."""
        from src.models import OrgMember as OrgMemberModel
        from src.models import User as UserModel

        state = await seed(
            db,
            users=[
                {"auth0_sub": "auth0|alice", "email": "alice@acme.io", "display_name": "Alice"},
                {"auth0_sub": "auth0|sa", "email": "sa@otto.io", "display_name": "Super Admin"},
            ],
            orgs=[{"name": "Acme", "slug": "acme", "created_by_sub": "auth0|alice"}],
            memberships=[{"user_sub": "auth0|alice", "org_slug": "acme", "role": "admin"}],
        )

        # Mark sa as super admin AND insert a stray OrgMember row to simulate data drift.
        sa = await db.get(UserModel, state["users"]["auth0|sa"].id)
        assert sa is not None
        sa.is_super_admin = True
        db.add(
            OrgMemberModel(
                user_id=sa.id,
                org_id=state["orgs"]["acme"].id,
                role="admin",
            )
        )
        await db.commit()

        fake_jwt.login_as("auth0|alice")

        # Both routes (slug-based and header-based) must hide the super admin.
        r_slug = await client.get("/orgs/acme/users")
        assert r_slug.status_code == 200
        emails_slug = {m["email"] for m in r_slug.json()}
        assert "alice@acme.io" in emails_slug
        assert "sa@otto.io" not in emails_slug

        acme_id = str(state["orgs"]["acme"].id)
        r_hdr = await client.get("/users", headers={"X-Org-Id": acme_id})
        assert r_hdr.status_code == 200
        emails_hdr = {m["email"] for m in r_hdr.json()}
        assert "sa@otto.io" not in emails_hdr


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
