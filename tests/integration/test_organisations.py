"""Organisation CRUD endpoints (Step 2)."""

from sqlalchemy import select

from src.auth.jwt import TokenPayload
from src.models import OrgMember, Organisation

ROLES_CLAIM = "http://localhost:5173/roles"


async def test_create_org_requires_create_orgs_permission(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[{"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Jane"}],
    )
    fake_jwt.login_as("auth0|jane", permissions=[])  # no create:orgs, no super_admin

    r = await client.post("/orgs", json={"name": "Acme", "slug": "acme"})
    assert r.status_code == 403
    assert "Insufficient permissions" in r.json()["detail"]


async def test_super_admin_can_create_without_create_orgs_permission(client, db, seed, fake_jwt):
    """Super-admins bypass the create:orgs permission requirement."""
    await seed(
        db,
        users=[{"auth0_sub": "auth0|sa", "email": "sa@otto.io", "display_name": "Super"}],
    )
    fake_jwt.payload = TokenPayload(
        sub="auth0|sa",
        permissions=[],  # no create:orgs
        exp=9_999_999_999,
        raw={ROLES_CLAIM: ["super_admin"]},
    )

    r = await client.post("/orgs", json={"name": "Globex", "slug": "globex"})
    assert r.status_code == 201, r.text
    assert r.json()["slug"] == "globex"


async def test_create_org_happy_path_makes_creator_admin(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[{"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Jane"}],
    )
    fake_jwt.login_as("auth0|jane", permissions=["create:orgs"])

    r = await client.post("/orgs", json={"name": "Acme Corp", "slug": "acme-corp"})
    assert r.status_code == 201, r.text

    body = r.json()
    assert body["slug"] == "acme-corp"
    assert body["name"] == "Acme Corp"
    assert body["role"] == "admin"
    assert body["is_active"] is True

    # Membership row exists
    org = await db.scalar(select(Organisation).where(Organisation.slug == "acme-corp"))
    assert org is not None
    member = await db.scalar(
        select(OrgMember).where(OrgMember.org_id == org.id)
    )
    assert member is not None
    assert member.role == "admin"
    assert member.invited_by is None


async def test_create_org_duplicate_slug_returns_409(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[{"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Jane"}],
        orgs=[{"slug": "acme", "name": "Acme", "created_by_sub": "auth0|jane"}],
    )
    fake_jwt.login_as("auth0|jane", permissions=["create:orgs"])

    r = await client.post("/orgs", json={"name": "Acme 2", "slug": "acme"})
    assert r.status_code == 409


async def test_create_org_rejects_bad_slugs(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[{"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Jane"}],
    )
    fake_jwt.login_as("auth0|jane", permissions=["create:orgs"])

    for bad in ("Acme", "acme-", "-acme", "acme corp", "a" * 101, ""):
        r = await client.post("/orgs", json={"name": "X", "slug": bad})
        assert r.status_code == 422, f"slug {bad!r} should have been rejected"


async def test_list_my_orgs_returns_only_membership(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[
            {"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Jane"},
            {"auth0_sub": "auth0|bob", "email": "bob@x.io", "display_name": "Bob"},
        ],
        orgs=[
            {"slug": "alpha", "name": "Alpha", "created_by_sub": "auth0|jane"},
            {"slug": "beta", "name": "Beta", "created_by_sub": "auth0|bob"},
            {"slug": "gamma", "name": "Gamma", "created_by_sub": "auth0|jane", "is_active": False},
        ],
        memberships=[
            {"user_sub": "auth0|jane", "org_slug": "alpha", "role": "admin"},
            {"user_sub": "auth0|jane", "org_slug": "gamma", "role": "admin"},
            {"user_sub": "auth0|bob", "org_slug": "beta", "role": "admin"},
        ],
    )
    fake_jwt.login_as("auth0|jane")

    r = await client.get("/orgs")
    assert r.status_code == 200
    slugs = sorted(o["slug"] for o in r.json())
    # gamma is disabled → excluded; beta is bob's → excluded
    assert slugs == ["alpha"]


async def test_get_and_patch_org(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[
            {"auth0_sub": "auth0|admin", "email": "a@x.io", "display_name": "A"},
            {"auth0_sub": "auth0|viewer", "email": "v@x.io", "display_name": "V"},
        ],
        orgs=[{"slug": "acme", "name": "Acme", "created_by_sub": "auth0|admin"}],
        memberships=[
            {"user_sub": "auth0|admin", "org_slug": "acme", "role": "admin"},
            {"user_sub": "auth0|viewer", "org_slug": "acme", "role": "viewer"},
        ],
    )

    # Viewer can GET
    fake_jwt.login_as("auth0|viewer")
    r = await client.get("/orgs/acme")
    assert r.status_code == 200
    assert r.json()["role"] == "viewer"

    # Viewer cannot PATCH
    r = await client.patch("/orgs/acme", json={"name": "Renamed"})
    assert r.status_code == 403

    # Admin can PATCH
    fake_jwt.login_as("auth0|admin")
    r = await client.patch("/orgs/acme", json={"name": "Renamed", "is_active": False})
    assert r.status_code == 200
    assert r.json()["name"] == "Renamed"
    assert r.json()["is_active"] is False

    # Now disabled — admin's own GET should now 403 because require_org_role rejects disabled orgs
    r = await client.get("/orgs/acme")
    assert r.status_code == 403
