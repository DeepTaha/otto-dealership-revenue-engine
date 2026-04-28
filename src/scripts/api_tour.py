"""End-to-end API tour.

Step 1 — repairs the DB so it matches the `sub` claim in your Auth0 JWT
(creates the user row, ensures they're admin of at least one org).
Step 2 — walks through every endpoint with that token and prints each response.

Requires the FastAPI server to be running locally (or pass --base-url).

Usage:
    # Get a real user JWT (from your React app or the Auth0 dashboard's
    # "Quickstart > API > Test" panel), then:
    python -m src.scripts.api_tour --token "eyJ..."

    # Skip the invite step which actually creates a real Auth0 user + email:
    python -m src.scripts.api_tour --token "$TOKEN" --skip-invite

    # Point at a non-default URL:
    python -m src.scripts.api_tour --token "$TOKEN" --base-url http://localhost:8000
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import sys
import time
from typing import Any

import httpx
from sqlalchemy import select

from src.core.settings import get_settings
from src.db import SessionLocal
from src.models import OrgMember, Organisation, User


# ---------------------------------------------------------------------------
# JWT (decode only — signature already verified by FastAPI on the request)
# ---------------------------------------------------------------------------


def decode_jwt(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Not a JWT (expected 3 dot-separated parts)")
    payload = parts[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


# ---------------------------------------------------------------------------
# Step 1 — repair the DB
# ---------------------------------------------------------------------------


async def repair_user(payload: dict[str, Any]) -> tuple[Any, str]:
    """Make sure a User row exists whose auth0_sub matches the JWT sub.
    Returns (user_id, email).
    """
    sub = payload["sub"]
    if sub.endswith("@clients"):
        sys.exit(
            f"\nERROR: token sub={sub!r} ends in '@clients' — that's an M2M "
            "(Management API) token, not a user token. Get a token by logging "
            "in as a real user via the Universal Login."
        )

    email = payload.get("email")
    name = payload.get("name") or payload.get("nickname")
    if not email:
        # access tokens often don't carry the email claim — fall back to a
        # deterministic placeholder so the row can be created.
        email = f"{sub.replace('|', '_')}@placeholder.local"
        print(f"[repair] JWT has no 'email' claim; using placeholder {email}")

    async with SessionLocal() as session:
        existing_by_sub = await session.scalar(select(User).where(User.auth0_sub == sub))
        if existing_by_sub:
            print(f"[repair] OK — user already exists with matching sub: id={existing_by_sub.id}")
            if not existing_by_sub.is_active:
                existing_by_sub.is_active = True
                await session.commit()
                print("[repair] flipped is_active=True")
            return existing_by_sub.id, existing_by_sub.email

        existing_by_email = await session.scalar(select(User).where(User.email == email))
        if existing_by_email:
            old = existing_by_email.auth0_sub
            print(
                f"[repair] Found row by email with mismatched sub={old!r}; "
                f"updating auth0_sub to {sub!r}"
            )
            existing_by_email.auth0_sub = sub
            existing_by_email.is_active = True
            await session.commit()
            return existing_by_email.id, existing_by_email.email

        print(f"[repair] Creating new user row: sub={sub} email={email}")
        new_user = User(
            auth0_sub=sub,
            email=email,
            display_name=name or email.split("@")[0],
            is_active=True,
        )
        session.add(new_user)
        await session.commit()
        await session.refresh(new_user)
        return new_user.id, new_user.email


async def ensure_admin_org(user_id: Any) -> str:
    """Make sure the user is admin of at least one active org."""
    async with SessionLocal() as session:
        existing_admin = await session.scalar(
            select(Organisation)
            .join(OrgMember, OrgMember.org_id == Organisation.id)
            .where(
                OrgMember.user_id == user_id,
                OrgMember.role == "admin",
                Organisation.is_active.is_(True),
            )
        )
        if existing_admin:
            print(f"[repair] OK — already admin of org slug={existing_admin.slug}")
            return existing_admin.slug

        slug = "tour-org"
        org = await session.scalar(select(Organisation).where(Organisation.slug == slug))
        if org is None:
            print(f"[repair] Creating org slug={slug} with user as admin")
            org = Organisation(name="Tour Org", slug=slug, created_by=user_id, is_active=True)
            session.add(org)
            await session.flush()
            session.add(OrgMember(user_id=user_id, org_id=org.id, role="admin"))
        else:
            print(f"[repair] Org slug={slug} exists; promoting user to admin")
            membership = await session.scalar(
                select(OrgMember).where(
                    OrgMember.user_id == user_id, OrgMember.org_id == org.id
                )
            )
            if membership is None:
                session.add(OrgMember(user_id=user_id, org_id=org.id, role="admin"))
            else:
                membership.role = "admin"
            if not org.is_active:
                org.is_active = True
        await session.commit()
        return slug


# ---------------------------------------------------------------------------
# Step 2 — HTTP tour
# ---------------------------------------------------------------------------


def _print_response(method: str, path: str, response: httpx.Response, expected: int | None) -> None:
    marker = "OK" if expected is None or response.status_code == expected else "!!"
    print(f"\n{marker}  {method:6s} {path}  ->  {response.status_code}")
    try:
        body = response.json()
        rendered = json.dumps(body, indent=2, default=str)
        if len(rendered) > 800:
            rendered = rendered[:800] + "\n   ...(truncated)"
        print("   " + rendered.replace("\n", "\n   "))
    except ValueError:
        text = response.text or "(empty body)"
        print("   " + text[:400])


async def call(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    *,
    expect: int | None = None,
    json_body: Any = None,
    extra_headers: dict[str, str] | None = None,
) -> httpx.Response:
    response = await client.request(
        method, path, json=json_body, headers=extra_headers or {}
    )
    _print_response(method, path, response, expect)
    return response


async def tour(
    base_url: str,
    token: str,
    *,
    skip_invite: bool,
    org_slug_seeded: str,
) -> None:
    settings = get_settings()
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(base_url=base_url, headers=headers, timeout=30.0) as client:
        # /me
        me_resp = await call(client, "GET", "/me", expect=200)
        if me_resp.status_code != 200:
            print("\nAborting tour because GET /me failed.")
            return
        me = me_resp.json()
        permissions = me.get("permissions", [])

        # Optional: create a fresh org if the JWT carries create:orgs
        if "create:orgs" in permissions:
            new_slug = f"tour-{int(time.time())}"
            await call(
                client,
                "POST",
                "/orgs",
                expect=201,
                json_body={"name": f"Tour {new_slug}", "slug": new_slug},
            )
        else:
            print("\n[skip] JWT has no 'create:orgs' permission — not exercising POST /orgs")

        # GET /orgs
        await call(client, "GET", "/orgs", expect=200)

        # Pick the org we know we admin (from repair step)
        slug = org_slug_seeded
        await call(client, "GET", f"/orgs/{slug}", expect=200)
        await call(
            client,
            "PATCH",
            f"/orgs/{slug}",
            expect=200,
            json_body={"name": "Tour Org (touched by api_tour)"},
        )

        # List members
        await call(client, "GET", f"/orgs/{slug}/users", expect=200)

        # Invite + role change + delete (creates a real Auth0 user — opt-out via flag)
        if skip_invite:
            print("\n[skip] --skip-invite — not exercising the invite/patch/delete cycle")
        else:
            invite_email = f"e2e+{int(time.time())}@example.com"
            print(f"\n[invite] using throwaway email {invite_email}")
            invite_resp = await call(
                client,
                "POST",
                f"/orgs/{slug}/users",
                expect=201,
                json_body={
                    "email": invite_email,
                    "display_name": "E2E Test User",
                    "role": "editor",
                },
            )
            if invite_resp.status_code == 201:
                invited = invite_resp.json()
                new_user_id = invited["user_id"]
                await call(
                    client,
                    "PATCH",
                    f"/orgs/{slug}/users/{new_user_id}",
                    expect=200,
                    json_body={"role": "viewer"},
                )
                await call(
                    client,
                    "DELETE",
                    f"/orgs/{slug}/users/{new_user_id}",
                    expect=204,
                )
                print(
                    f"[invite] cleaned up DB membership; the Auth0 user "
                    f"{invited['auth0_sub']} still exists — delete it from the "
                    "Auth0 dashboard if you want to fully clean up."
                )

        # /internal/sync — uses the shared secret, not the JWT
        sub = me["auth0_sub"]
        await call(
            client,
            "POST",
            "/internal/sync",
            expect=200,
            json_body={
                "sub": sub,
                "display_name": me.get("display_name"),
                "avatar_url": me.get("avatar_url"),
            },
            extra_headers={"x-internal-secret": settings.INTERNAL_SYNC_SECRET},
        )

        # 401 sanity check on /internal/sync
        await call(
            client,
            "POST",
            "/internal/sync",
            expect=401,
            json_body={"sub": sub},
            extra_headers={"x-internal-secret": "wrong-secret"},
        )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--token", required=True, help="Auth0 user access token (JWT).")
    p.add_argument("--base-url", default="http://localhost:8000", help="API base URL.")
    p.add_argument(
        "--skip-invite",
        action="store_true",
        help="Skip POST /orgs/{slug}/users (which creates a real Auth0 user).",
    )
    return p.parse_args()


async def _amain() -> int:
    args = _parse_args()
    settings = get_settings()

    payload = decode_jwt(args.token)
    print("=== JWT claims ===")
    print(f"sub         : {payload.get('sub')}")
    print(f"aud         : {payload.get('aud')}")
    print(f"iss         : {payload.get('iss')}")
    print(f"permissions : {payload.get('permissions', [])}")

    expected_iss = f"https://{settings.AUTH0_DOMAIN}/"
    if payload.get("iss") != expected_iss:
        print(f"\n[warn] JWT iss={payload.get('iss')!r} != expected {expected_iss!r}")
    aud = payload.get("aud")
    aud_list = aud if isinstance(aud, list) else [aud]
    if settings.AUTH0_AUDIENCE not in aud_list:
        print(
            f"\n[warn] AUTH0_AUDIENCE={settings.AUTH0_AUDIENCE!r} not in JWT aud {aud_list!r}"
        )

    print("\n=== Step 1: repair DB ===")
    user_id, email = await repair_user(payload)
    org_slug = await ensure_admin_org(user_id)
    print(f"[repair] done. user_id={user_id} email={email} admin_of={org_slug}")

    print("\n=== Step 2: API tour ===")
    try:
        await tour(args.base_url, args.token, skip_invite=args.skip_invite, org_slug_seeded=org_slug)
    except httpx.ConnectError as exc:
        print(f"\nERROR: could not reach {args.base_url} — is uvicorn running?\n  {exc}")
        return 2

    print("\n=== Done ===")
    return 0


def main() -> None:
    sys.exit(asyncio.run(_amain()))


if __name__ == "__main__":
    main()
