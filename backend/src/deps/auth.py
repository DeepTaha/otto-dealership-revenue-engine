from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import cast

from fastapi import Depends, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.jwt import TokenPayload, bearer_scheme, decode_access_token
from src.core.settings import get_settings
from src.db import get_db
from src.models import Organisation, OrgMember, User


@dataclass(frozen=True)
class ServiceIdentity:
    """Non-user principal: an Auth0 client_credentials (M2M) caller.

    Mirrors the shape of `User` enough that handlers can branch on type,
    but carries token-derived authorization data instead of DB fields.
    """

    sub: str
    permissions: list[str]
    scopes: list[str]
    type: str = "service"


Principal = User | ServiceIdentity


async def get_token_payload(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> TokenPayload:
    return await decode_access_token(credentials)


async def get_principal(
    payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_db),
) -> Principal:
    """Resolve the authenticated principal — User OR ServiceIdentity.

    M2M tokens skip the DB and return a ServiceIdentity. User tokens are
    looked up by `auth0_sub`; if missing, behavior is governed by
    `AUTH0_AUTOCREATE_USERS` (default: 404).
    """
    if payload.is_m2m:
        return ServiceIdentity(
            sub=payload.sub,
            permissions=payload.permissions,
            scopes=payload.scopes,
        )

    user = await db.scalar(select(User).where(User.auth0_sub == payload.sub))
    if user is None:
        user = await _maybe_autocreate_user(payload, db)
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is disabled")
    return user


async def _maybe_autocreate_user(payload: TokenPayload, db: AsyncSession) -> User:
    settings = get_settings()
    if not settings.AUTH0_AUTOCREATE_USERS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Auth0 namespaces custom claims; access tokens commonly omit `email`
    # unless the API is configured to include it. Fall back to a namespaced claim.
    email = payload.raw.get("email") or payload.raw.get(f"https://{settings.AUTH0_DOMAIN}/email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot auto-provision user: token missing email claim",
        )

    user = User(
        auth0_sub=payload.sub,
        email=email,
        display_name=payload.raw.get("name"),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        # Race: another concurrent request inserted the same auth0_sub/email.
        await db.rollback()
        existing_user = await db.scalar(select(User).where(User.auth0_sub == payload.sub))
        if existing_user is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="User auto-provisioning race: record missing after rollback",
            ) from None
        user = existing_user
    else:
        await db.refresh(user)
    return user


async def get_current_user(
    principal: Principal = Depends(get_principal),
) -> User:
    """Strict dependency: rejects M2M tokens.

    Use this for endpoints that operate on a per-user resource (e.g. "my orgs").
    For endpoints that should accept either, depend on `get_principal` directly.
    """
    if isinstance(principal, ServiceIdentity):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This endpoint requires a user token, not a service token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return principal


def require_permission(permission: str) -> Callable[..., Awaitable[TokenPayload]]:
    """Authorize on either Auth0 RBAC `permissions` (user) or OAuth `scope` (M2M)."""

    async def guard(payload: TokenPayload = Depends(get_token_payload)) -> TokenPayload:
        granted = set(payload.permissions or []) | set(payload.scopes)
        if permission not in granted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return payload

    return guard


def require_org_role(*allowed_roles: str) -> Callable[..., Awaitable[OrgMember]]:
    """Org-membership check. User-only by design — M2M tokens have no org membership."""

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
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organisation",
            )
        member, org_is_active = row
        if not org_is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Organisation is disabled"
            )
        if member.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(allowed_roles)}",
            )
        return cast(OrgMember, member)

    return guard
