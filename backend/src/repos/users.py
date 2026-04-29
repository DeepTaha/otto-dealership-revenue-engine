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

    async def get_by_email(self, email: str) -> User | None:
        return cast(
            User | None,
            await self.db.scalar(select(User).where(User.email == email)),
        )

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return cast(User | None, await self.db.get(User, user_id))

    async def update(
        self,
        user: User,
        *,
        email: str | None = None,
        display_name: str | None = None,
    ) -> User:
        if email is not None:
            user.email = email
        if display_name is not None:
            user.display_name = display_name
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def delete(self, user: User) -> None:
        await self.db.delete(user)
        await self.db.commit()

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
