#!/usr/bin/env python3
"""
Seed a super-admin user directly into the local database.
The auth0_sub is a placeholder — it gets overwritten on first login
when Auth0 sends the real sub via the JWT.
Run: uv run python scripts/seed_super_admin.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select

from src.db import SessionLocal
from src.models import User

EMAIL = "taha@burntbrains.com"
DISPLAY_NAME = "Taha"
# Placeholder — will be overwritten by the real Auth0 sub on first login
# if AUTH0_AUTOCREATE_USERS=True, or you can update it manually after login.
AUTH0_SUB_PLACEHOLDER = f"auth0|local-placeholder-{EMAIL}"


async def seed() -> None:
    async with SessionLocal() as session:
        existing = await session.scalar(select(User).where(User.email == EMAIL))
        if existing:
            existing.is_super_admin = True
            await session.commit()
            print(f"Updated existing user {EMAIL} → is_super_admin=True")
            return

        user = User(
            auth0_sub=AUTH0_SUB_PLACEHOLDER,
            email=EMAIL,
            display_name=DISPLAY_NAME,
            is_super_admin=True,
            is_active=True,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        print(f"Created super-admin user:")
        print(f"  id:            {user.id}")
        print(f"  email:         {user.email}")
        print(f"  is_super_admin:{user.is_super_admin}")
        print(f"  auth0_sub:     {user.auth0_sub}")
        print()
        print("NOTE: auth0_sub is a placeholder. After the user logs in via Auth0,")
        print("update it with the real sub from the JWT (auth0|<id>).")


if __name__ == "__main__":
    asyncio.run(seed())
