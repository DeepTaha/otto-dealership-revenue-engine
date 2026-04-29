"""POST /internal/sync — Auth0 Post-Login Action target."""

from datetime import datetime, timezone

from sqlalchemy import select

from src.models import User


async def test_sync_updates_existing_profile(client, db, seed):
    state = await seed(
        db,
        users=[{"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Old Name"}],
    )

    r = await client.post(
        "/internal/sync",
        headers={"x-internal-secret": "test-internal-secret"},
        json={
            "sub": "auth0|jane",
            "display_name": "Jane Synced",
            "avatar_url": "https://cdn/test.png",
        },
    )
    assert r.status_code == 200

    user = await db.scalar(select(User).where(User.auth0_sub == "auth0|jane"))
    assert user.display_name == "Jane Synced"
    assert user.avatar_url == "https://cdn/test.png"
    assert user.last_synced_at is not None
    assert user.last_synced_at <= datetime.now(timezone.utc)


async def test_sync_unknown_sub_returns_404(client, db):
    r = await client.post(
        "/internal/sync",
        headers={"x-internal-secret": "test-internal-secret"},
        json={"sub": "auth0|ghost", "display_name": "Ghost"},
    )
    assert r.status_code == 404
    assert "User not found" in r.json()["detail"]


async def test_sync_wrong_secret_returns_401(client, db, seed):
    await seed(
        db,
        users=[{"auth0_sub": "auth0|jane", "email": "jane@x.io", "display_name": "Jane"}],
    )

    r = await client.post(
        "/internal/sync",
        headers={"x-internal-secret": "wrong-secret"},
        json={"sub": "auth0|jane", "display_name": "X"},
    )
    assert r.status_code == 401
