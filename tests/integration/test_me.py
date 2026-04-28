"""GET /me endpoint (Step 4)."""


async def test_me_returns_profile_and_orgs(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[{"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Jane"}],
        orgs=[
            {"slug": "alpha", "name": "Alpha", "created_by_sub": "auth0|jane"},
            {"slug": "beta", "name": "Beta", "created_by_sub": "auth0|jane"},
        ],
        memberships=[
            {"user_sub": "auth0|jane", "org_slug": "alpha", "role": "admin"},
            {"user_sub": "auth0|jane", "org_slug": "beta", "role": "editor"},
        ],
    )
    fake_jwt.login_as("auth0|jane", permissions=["create:orgs", "manage:users"])

    r = await client.get("/me")
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == "jane@x.io"
    assert body["auth0_sub"] == "auth0|jane"
    assert sorted(body["permissions"]) == ["create:orgs", "manage:users"]

    by_slug = {o["slug"]: o for o in body["organisations"]}
    assert by_slug["alpha"]["role"] == "admin"
    assert by_slug["beta"]["role"] == "editor"


async def test_me_includes_disabled_orgs_with_flag(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[{"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Jane"}],
        orgs=[
            {"slug": "alpha", "name": "Alpha", "created_by_sub": "auth0|jane"},
            {"slug": "frozen", "name": "Frozen", "created_by_sub": "auth0|jane", "is_active": False},
        ],
        memberships=[
            {"user_sub": "auth0|jane", "org_slug": "alpha", "role": "admin"},
            {"user_sub": "auth0|jane", "org_slug": "frozen", "role": "viewer"},
        ],
    )
    fake_jwt.login_as("auth0|jane")

    r = await client.get("/me")
    assert r.status_code == 200
    by_slug = {o["slug"]: o for o in r.json()["organisations"]}
    assert by_slug["alpha"]["is_active"] is True
    assert by_slug["frozen"]["is_active"] is False


async def test_me_unknown_user_returns_404(client, db, seed, fake_jwt):
    fake_jwt.login_as("auth0|nobody")
    r = await client.get("/me")
    assert r.status_code == 404


async def test_me_disabled_user_returns_403(client, db, seed, fake_jwt):
    await seed(
        db,
        users=[
            {
                "auth0_sub": "auth0|frozen",
                "email": "f@x.io",
                "display_name": "F",
                "is_active": False,
            }
        ],
    )
    fake_jwt.login_as("auth0|frozen")
    r = await client.get("/me")
    assert r.status_code == 403
