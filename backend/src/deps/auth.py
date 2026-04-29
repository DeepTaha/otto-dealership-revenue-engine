from collections.abc import Awaitable, Callable

from fastapi import Depends, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.jwt import TokenPayload, bearer_scheme, decode_access_token
from src.db import get_db
from src.models import OrgMember, User
from src.repos.users import OrgMemberRepo, UserRepo


async def get_token_payload(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> TokenPayload:
    return await decode_access_token(credentials)


async def get_current_user(
    payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await UserRepo(db).get_by_auth0_sub(payload.sub)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is disabled")
    return user


def require_permission(permission: str) -> Callable[..., Awaitable[TokenPayload]]:
    async def guard(payload: TokenPayload = Depends(get_token_payload)) -> TokenPayload:
        if permission not in (payload.permissions or []):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return payload

    return guard


def require_org_role(*allowed_roles: str) -> Callable[..., Awaitable[OrgMember]]:
    async def guard(
        org_slug: str = Path(...),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> OrgMember:
        row = (
            await db.execute(
                select(OrgMember, Organisation.is_active)
                .join(Organisation, Organisation.id == OrgMember.org_id)
                .where(Organisation.slug == org_slug, OrgMember.user_id == user.id)
            )
        ).first()
        if not row:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organisation")
        member, org_is_active = row
        if not org_is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organisation is disabled")
        if member.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(allowed_roles)}",
            )
        return member

    return guard
