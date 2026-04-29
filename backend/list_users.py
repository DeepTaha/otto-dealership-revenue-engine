#!/usr/bin/env python3
"""
Script to list all users in the database
"""
import asyncio
import sys
from pathlib import Path

# Add the backend directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

from sqlalchemy import select
from src.db import SessionLocal
from src.models import User


async def list_all_users():
    """List all users in the database"""
    async with SessionLocal() as session:
        result = await session.execute(
            select(User).order_by(User.created_at)
        )
        users = result.scalars().all()
        
        if not users:
            print("No users found in the database.")
            return
            
        print(f"Found {len(users)} users:")
        print("-" * 80)
        print(f"{'ID':<36} {'Email':<30} {'Display Name':<20} {'Active':<8} {'Created At'}")
        print("-" * 80)
        
        for user in users:
            print(f"{str(user.id):<36} {user.email:<30} {(user.display_name or 'N/A'):<20} {user.is_active:<8} {user.created_at}")
        
        print("-" * 80)
        print(f"Total: {len(users)} users")


if __name__ == "__main__":
    asyncio.run(list_all_users())
