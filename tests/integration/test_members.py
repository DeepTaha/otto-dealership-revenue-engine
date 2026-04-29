"""Member management endpoints (Step 3): list / change role / remove."""

from sqlalchemy import select

from src.models import OrgMember


async def _seed_acme_with(db, seed, *member_specs):
    """member_specs: tuples of (sub, email, role)."""
    users = [
        {"auth0_sub": sub, "email": email, "display_name": email.split("@")[0]}
        for sub, email, _ in member_specs
    ]
    orgs = [{"slug": "acme", "name": "Acme", "created_by_sub": member_specs[0][0]}]
    memberships = [
        {"user_sub": sub, "org_slug": "acme", "role": role}
        for sub, _, role in member_specs
    ]
    return await seed(db, users=users, orgs=orgs, memberships=memberships)


async def test_list_members_visible_to_any_member(client, db, seed, fake_jwt):
    await _seed_acme_with(
        db,
        seed,
        ("auth0|a", "a@x.io", "admin"),
        ("auth0|b", "b@x.io", "editor"),
        ("auth0|c", "c@x.io", "viewer"),
    )
    fake_jwt.login_as("auth0|c")

    r = await client.get("/orgs/acme/users")
    assert r.status_code == 200
    body = r.json()
    assert {m["email"] for m in body} == {"a@x.io", "b@x.io", "c@x.io"}
    assert {m["role"] for m in body} == {"admin", "editor", "viewer"}


async def test_change_role_admin_only(client, db, seed, fake_jwt):
    state = await _seed_acme_with(
        db,
        seed,
        ("auth0|a", "a@x.io", "admin"),
        ("auth0|b", "b@x.io", "viewer"),
    )
    target_id = str(state["users"]["auth0|b"].id)

    fake_jwt.login_as("auth0|b")
    r = await client.patch(f"/orgs/acme/users/{target_id}", json={"role": "admin"})
    assert r.status_code == 403

    fake_jwt.login_as("auth0|a")
    r = await client.patch(f"/orgs/acme/users/{target_id}", json={"role": "editor"})
    assert r.status_code == 200
    assert r.json()["role"] == "editor"


async def test_cannot_demote_last_admin(client, db, seed, fake_jwt):
    state = await _seed_acme_with(
        db,
        seed,
        ("auth0|a", "a@x.io", "admin"),
        ("auth0|b", "b@x.io", "viewer"),
    )
    target_id = str(state["users"]["auth0|a"].id)
    fake_jwt.login_as("auth0|a")

    r = await client.patch(f"/orgs/acme/users/{target_id}", json={"role": "viewer"})
    assert r.status_code == 409
    assert "last admin" in r.json()["detail"]


async def test_demote_admin_when_other_admin_exists(client, db, seed, fake_jwt):
    state = await _seed_acme_with(
        db,
        seed,
        ("auth0|a", "a@x.io", "admin"),
        ("auth0|b", "b@x.io", "admin"),
    )
    target_id = str(state["users"]["auth0|b"].id)
    fake_jwt.login_as("auth0|a")

    r = await client.patch(f"/orgs/acme/users/{target_id}", json={"role": "viewer"})
    assert r.status_code == 200
    assert r.json()["role"] == "viewer"


async def test_remove_member(client, db, seed, fake_jwt):
    state = await _seed_acme_with(
        db,
        seed,
        ("auth0|a", "a@x.io", "admin"),
        ("auth0|b", "b@x.io", "editor"),
    )
    target_id = str(state["users"]["auth0|b"].id)
    fake_jwt.login_as("auth0|a")

    r = await client.delete(f"/orgs/acme/users/{target_id}")
    assert r.status_code == 204

    remaining = await db.scalar(
        select(OrgMember).where(OrgMember.user_id == state["users"]["auth0|b"].id)
    )
    assert remaining is None


async def test_cannot_remove_last_admin(client, db, seed, fake_jwt):
    state = await _seed_acme_with(
        db,
        seed,
        ("auth0|a", "a@x.io", "admin"),
        ("auth0|b", "b@x.io", "viewer"),
    )
    target_id = str(state["users"]["auth0|a"].id)
    fake_jwt.login_as("auth0|a")

    r = await client.delete(f"/orgs/acme/users/{target_id}")
    assert r.status_code == 409
    assert "last admin" in r.json()["detail"]


async def test_remove_unknown_member_404(client, db, seed, fake_jwt):
    await _seed_acme_with(db, seed, ("auth0|a", "a@x.io", "admin"))
    fake_jwt.login_as("auth0|a")

    r = await client.delete("/orgs/acme/users/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
