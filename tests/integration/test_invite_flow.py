"""POST /orgs/{slug}/users — the invite flow (Steps 3 + 7)."""

from sqlalchemy import func, select

from src.models import OrgMember, User


async def _seed_admin_org(seed, db, fake_jwt):
    state = await seed(
        db,
        users=[
            {"auth0_sub": "auth0|admin", "email": "admin@acme.io", "display_name": "Admin"},
        ],
        orgs=[
            {"slug": "acme", "name": "Acme", "created_by_sub": "auth0|admin"},
        ],
        memberships=[
            {"user_sub": "auth0|admin", "org_slug": "acme", "role": "admin"},
        ],
    )
    fake_jwt.login_as("auth0|admin", permissions=["create:orgs"])
    return state


async def test_invite_happy_path(client, db, seed, fake_jwt, fake_auth0):
    await _seed_admin_org(seed, db, fake_jwt)

    r = await client.post(
        "/orgs/acme/users",
        json={"email": "new@acme.io", "display_name": "New User", "role": "editor"},
    )
    assert r.status_code == 201, r.text

    body = r.json()
    assert body["status"] == "invited"
    assert body["email"] == "new@acme.io"
    assert body["auth0_sub"] == "auth0|new"
    assert body["password_email_sent"] is True

    # Auth0 received all 3 calls
    assert fake_auth0.created == ["auth0|new"]
    assert fake_auth0.assigned == [("auth0|new", "rol_editor")]
    assert fake_auth0.emailed == ["auth0|new"]
    assert fake_auth0.deleted == []

    # DB has the user + the membership
    user = await db.scalar(select(User).where(User.auth0_sub == "auth0|new"))
    assert user is not None and user.email == "new@acme.io"
    member_count = await db.scalar(
        select(func.count())
        .select_from(OrgMember)
        .where(OrgMember.user_id == user.id)
    )
    assert member_count == 1


async def test_invite_conflict_returns_409(client, db, seed, fake_jwt, fake_auth0):
    await _seed_admin_org(seed, db, fake_jwt)
    fake_auth0.conflict_on_create = True

    r = await client.post(
        "/orgs/acme/users",
        json={"email": "dup@acme.io", "display_name": "Dup", "role": "viewer"},
    )
    assert r.status_code == 409
    assert "already exists" in r.json()["detail"]

    # Nothing landed in our DB
    cnt = await db.scalar(select(func.count()).select_from(User).where(User.email == "dup@acme.io"))
    assert cnt == 0


async def test_invite_assign_failure_rolls_back_auth0(client, db, seed, fake_jwt, fake_auth0):
    await _seed_admin_org(seed, db, fake_jwt)
    fake_auth0.fail_at = "assign"

    r = await client.post(
        "/orgs/acme/users",
        json={"email": "af@acme.io", "display_name": "AF", "role": "editor"},
    )
    assert r.status_code == 502
    assert "role assignment failed" in r.json()["detail"]

    # Auth0 user was created, then deleted as part of rollback
    assert fake_auth0.created == ["auth0|af"]
    assert fake_auth0.deleted == ["auth0|af"]

    # No DB row
    user = await db.scalar(select(User).where(User.auth0_sub == "auth0|af"))
    assert user is None


async def test_invite_assign_failure_orphan_when_delete_also_fails(
    client, db, seed, fake_jwt, fake_auth0
):
    await _seed_admin_org(seed, db, fake_jwt)
    fake_auth0.fail_at = "assign"

    # Make delete also fail by toggling fail_at when delete is attempted.
    # Simpler: subclass-style override on the instance.
    original_delete = fake_auth0.delete_user

    async def fail_delete(sub):  # noqa: ARG001
        from src.services.auth0_management import Auth0Error

        raise Auth0Error("delete boom")

    fake_auth0.delete_user = fail_delete  # type: ignore[method-assign]

    r = await client.post(
        "/orgs/acme/users",
        json={"email": "afo@acme.io", "display_name": "AFO", "role": "editor"},
    )
    assert r.status_code == 502
    assert "orphaned auth0_sub=auth0|afo" in r.json()["detail"]

    fake_auth0.delete_user = original_delete  # restore for fixture cleanup symmetry


async def test_invite_email_failure_still_returns_201(client, db, seed, fake_jwt, fake_auth0):
    await _seed_admin_org(seed, db, fake_jwt)
    fake_auth0.fail_at = "email"

    r = await client.post(
        "/orgs/acme/users",
        json={"email": "ef@acme.io", "display_name": "EF", "role": "viewer"},
    )
    assert r.status_code == 201
    assert r.json()["password_email_sent"] is False

    # No rollback
    assert fake_auth0.deleted == []
    user = await db.scalar(select(User).where(User.auth0_sub == "auth0|ef"))
    assert user is not None


async def test_invite_requires_admin_role(client, db, seed, fake_jwt):
    state = await seed(
        db,
        users=[
            {"auth0_sub": "auth0|admin", "email": "admin@acme.io", "display_name": "Admin"},
            {"auth0_sub": "auth0|viewer", "email": "viewer@acme.io", "display_name": "Viewer"},
        ],
        orgs=[{"slug": "acme", "name": "Acme", "created_by_sub": "auth0|admin"}],
        memberships=[
            {"user_sub": "auth0|admin", "org_slug": "acme", "role": "admin"},
            {"user_sub": "auth0|viewer", "org_slug": "acme", "role": "viewer"},
        ],
    )
    fake_jwt.login_as("auth0|viewer")

    r = await client.post(
        "/orgs/acme/users",
        json={"email": "x@acme.io", "display_name": "X", "role": "viewer"},
    )
    assert r.status_code == 403
    assert "Requires role" in r.json()["detail"]


async def test_invite_outsider_gets_403(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[
            {"auth0_sub": "auth0|admin", "email": "admin@acme.io", "display_name": "Admin"},
            {"auth0_sub": "auth0|outsider", "email": "out@acme.io", "display_name": "Out"},
        ],
        orgs=[{"slug": "acme", "name": "Acme", "created_by_sub": "auth0|admin"}],
        memberships=[
            {"user_sub": "auth0|admin", "org_slug": "acme", "role": "admin"},
        ],
    )
    fake_jwt.login_as("auth0|outsider")

    r = await client.post(
        "/orgs/acme/users",
        json={"email": "x@acme.io", "display_name": "X", "role": "viewer"},
    )
    assert r.status_code == 403
    assert "Not a member" in r.json()["detail"]


async def test_invite_blocked_when_org_disabled(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[
            {"auth0_sub": "auth0|admin", "email": "admin@acme.io", "display_name": "Admin"},
        ],
        orgs=[
            {"slug": "acme", "name": "Acme", "created_by_sub": "auth0|admin", "is_active": False},
        ],
        memberships=[
            {"user_sub": "auth0|admin", "org_slug": "acme", "role": "admin"},
        ],
    )
    fake_jwt.login_as("auth0|admin")

    r = await client.post(
        "/orgs/acme/users",
        json={"email": "x@acme.io", "display_name": "X", "role": "viewer"},
    )
    assert r.status_code == 403
    assert "disabled" in r.json()["detail"]
