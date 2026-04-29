import uuid
from typing import cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Organisation, OrgMember, User
from src.schemas.users import UserRole


class UserRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_auth0_sub(self, auth0_sub: str) -> User | None:
        return cast(
            User | None,
            await self.db.scalar(select(User).where(User.auth0_sub == auth0_sub)),
        )

    async def create_with_org_membership(
        self,
        *,
        auth0_sub: str,
        email: str,
        display_name: str,
        org_id: uuid.UUID,
        role: UserRole,
        invited_by: uuid.UUID,
    ) -> User:
        async with self.db.begin():
            user = User(auth0_sub=auth0_sub, email=email, display_name=display_name)
            self.db.add(user)
            await self.db.flush()
            self.db.add(
                OrgMember(
                    user_id=user.id,
                    org_id=org_id,
                    role=role,
                    invited_by=invited_by,
                )
            )
        return user


class OrgMemberRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_member_by_org_slug(
        self,
        *,
        org_slug: str,
        user_id: uuid.UUID,
    ) -> OrgMember | None:
        return cast(
            OrgMember | None,
            await self.db.scalar(
                select(OrgMember)
                .join(Organisation, Organisation.id == OrgMember.org_id)
                .where(Organisation.slug == org_slug, OrgMember.user_id == user_id)
            ),
        )
