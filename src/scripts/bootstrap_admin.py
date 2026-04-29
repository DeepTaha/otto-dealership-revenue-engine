"""Bootstrap the first admin user.

Creates the very first user in Auth0 + the database so the rest of the
admin-only flows (creating organisations, inviting more users) can start.

Usage:
    python -m src.scripts.bootstrap_admin --email founder@example.com --name "Jane Founder"
    python -m src.scripts.bootstrap_admin --email a@b.com --name "A B" --org-name "Acme" --org-slug acme
    python -m src.scripts.bootstrap_admin --email a@b.com --name "A B" --auth0-sub auth0|abc123 --no-send-email

Idempotent on email — re-running with the same email will reuse the existing
DB user row and (optionally) attach a new org membership.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys

from sqlalchemy import select

from src.core.settings import get_settings
from src.db import SessionLocal
from src.models import OrgMember, Organisation, User
from src.services.auth0_management import (
    Auth0Error,
    get_auth0_client,
    shutdown_auth0_client,
)

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?$")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bootstrap the first admin user.")
    parser.add_argument("--email", required=True, help="Admin email address.")
    parser.add_argument("--name", required=True, help="Admin display name.")
    parser.add_argument(
        "--auth0-sub",
        default=None,
        help="Existing Auth0 user_id (e.g. 'auth0|abc'). If omitted, a new Auth0 user is created.",
    )
    parser.add_argument(
        "--no-send-email",
        dest="send_email",
        action="store_false",
        help="Skip the Auth0 password-setup email.",
    )
    parser.add_argument(
        "--no-assign-role",
        dest="assign_role",
        action="store_false",
        help="Skip assigning the Auth0 'admin' role.",
    )
    parser.add_argument("--org-name", default=None, help="Optional starter organisation name.")
    parser.add_argument("--org-slug", default=None, help="Optional starter organisation slug.")
    parser.set_defaults(send_email=True, assign_role=True)
    return parser.parse_args(argv)


async def _ensure_auth0_user(args: argparse.Namespace) -> str:
    if args.auth0_sub:
        print(f"[bootstrap] Using provided auth0_sub: {args.auth0_sub}")
        return args.auth0_sub

    auth0 = get_auth0_client()
    print(f"[bootstrap] Creating Auth0 user for {args.email}...")
    auth0_user = await auth0.create_user(email=args.email, name=args.name)
    sub = auth0_user["user_id"]
    print(f"[bootstrap] Auth0 user created: {sub}")
    return sub


async def _maybe_assign_role(auth0_sub: str, role_id: str) -> None:
    auth0 = get_auth0_client()
    try:
        await auth0.assign_role(auth0_sub, role_id)
        print(f"[bootstrap] Assigned Auth0 role: {role_id}")
    except Auth0Error as exc:
        print(f"[bootstrap] WARNING: failed to assign Auth0 role ({exc})", file=sys.stderr)


async def _maybe_send_email(auth0_sub: str) -> None:
    auth0 = get_auth0_client()
    try:
        await auth0.send_password_setup_email(auth0_sub)
        print("[bootstrap] Password-setup email queued by Auth0.")
    except Auth0Error as exc:
        print(f"[bootstrap] WARNING: failed to send setup email ({exc})", file=sys.stderr)


async def _bootstrap(args: argparse.Namespace) -> int:
    if args.org_slug and not SLUG_RE.match(args.org_slug):
        print(f"[bootstrap] ERROR: invalid --org-slug '{args.org_slug}'", file=sys.stderr)
        return 2
    if args.org_name and not args.org_slug:
        print("[bootstrap] ERROR: --org-name requires --org-slug", file=sys.stderr)
        return 2
    if args.org_slug and not args.org_name:
        print("[bootstrap] ERROR: --org-slug requires --org-name", file=sys.stderr)
        return 2

    settings = get_settings()
    auth0_sub = await _ensure_auth0_user(args)

    if args.assign_role:
        await _maybe_assign_role(auth0_sub, settings.AUTH0_ROLE_ID_ADMIN)
    if args.send_email and not args.auth0_sub:
        await _maybe_send_email(auth0_sub)

    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.auth0_sub == auth0_sub))
        if user is None:
            user = await session.scalar(select(User).where(User.email == args.email))

        if user is None:
            user = User(
                auth0_sub=auth0_sub,
                email=args.email,
                display_name=args.name,
                is_active=True,
            )
            session.add(user)
            await session.flush()
            print(f"[bootstrap] Created DB user: id={user.id}")
        else:
            print(f"[bootstrap] Reusing existing DB user: id={user.id}")
            if user.auth0_sub != auth0_sub:
                print(
                    f"[bootstrap] WARNING: existing user.auth0_sub={user.auth0_sub} differs "
                    f"from requested {auth0_sub} — leaving DB row unchanged.",
                    file=sys.stderr,
                )

        if args.org_slug:
            org = await session.scalar(
                select(Organisation).where(Organisation.slug == args.org_slug)
            )
            if org is None:
                org = Organisation(
                    name=args.org_name,
                    slug=args.org_slug,
                    created_by=user.id,
                    is_active=True,
                )
                session.add(org)
                await session.flush()
                print(f"[bootstrap] Created organisation: id={org.id} slug={org.slug}")
            else:
                print(f"[bootstrap] Reusing existing organisation: id={org.id} slug={org.slug}")

            existing_member = await session.scalar(
                select(OrgMember).where(
                    OrgMember.user_id == user.id,
                    OrgMember.org_id == org.id,
                )
            )
            if existing_member is None:
                session.add(
                    OrgMember(
                        user_id=user.id,
                        org_id=org.id,
                        role="admin",
                        invited_by=None,
                    )
                )
                print(f"[bootstrap] Added user as admin of org {org.slug}")
            else:
                if existing_member.role != "admin":
                    existing_member.role = "admin"
                    print(f"[bootstrap] Promoted existing member to admin in org {org.slug}")
                else:
                    print(f"[bootstrap] User is already admin of org {org.slug}")

        await session.commit()

    print("[bootstrap] Done.")
    return 0


async def _main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        return await _bootstrap(args)
    finally:
        await shutdown_auth0_client()


def main() -> None:
    sys.exit(asyncio.run(_main()))


if __name__ == "__main__":
    main()
