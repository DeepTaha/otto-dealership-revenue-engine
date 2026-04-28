from collections.abc import Callable

from fastapi import Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.jwt import TokenPayload, bearer_scheme, decode_access_token
from src.db import get_db
from src.models import OrgMember, Organisation, User


async def get_token_payload(credentials=Depends(bearer_scheme)) -> TokenPayload:
    return await decode_access_token(credentials)


async def get_current_user(
    payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await db.scalar(select(User).where(User.auth0_sub == payload.sub))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is disabled")
    return user


def require_permission(permission: str) -> Callable:
    async def guard(payload: TokenPayload = Depends(get_token_payload)) -> TokenPayload:
        if permission not in (payload.permissions or []):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return payload

    return guard


def require_org_role(*allowed_roles: str) -> Callable:
    async def guard(
        org_slug: str = Path(...),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> OrgMember:
        member = await db.scalar(
            select(OrgMember)
            .join(Organisation, Organisation.id == OrgMember.org_id)
            .where(Organisation.slug == org_slug, OrgMember.user_id == user.id)
        )
        if not member:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organisation")
        if member.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail=f"Requires role: {', '.join(allowed_roles)}"
            )
        return member

    return guard
