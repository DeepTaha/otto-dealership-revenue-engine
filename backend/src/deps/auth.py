import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from fastapi import Cookie, Depends, Header, HTTPException, Path, status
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

    # Keep is_super_admin in sync with Auth0 role on every authenticated request.
    token_is_super = get_settings().AUTH0_SUPER_ADMIN_ROLE_NAME in payload.roles
    if user.is_super_admin != token_is_super:
        user.is_super_admin = token_is_super
        await db.commit()
        await db.refresh(user)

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


def require_permission_or_super_admin(
    permission: str,
) -> Callable[..., Awaitable[None]]:
    """Pass if the caller has `permission` (user RBAC or M2M scope) OR is a super admin.

    Super admins manage the platform regardless of which RBAC permissions are
    attached to their Auth0 user, so platform-level endpoints should accept
    either claim. M2M callers are super-admin-ineligible and must hold the
    OAuth scope explicitly.
    """

    async def guard(
        payload: TokenPayload = Depends(get_token_payload),
        principal: Principal = Depends(get_principal),
    ) -> None:
        granted = set(payload.permissions or []) | set(payload.scopes)
        if permission in granted:
            return
        if isinstance(principal, User) and principal.is_super_admin:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )

    return guard


async def get_org_id(
    org_id: str | None = Cookie(default=None),
    x_org_id: str | None = Header(default=None, alias="X-Org-Id"),
) -> uuid.UUID:
    """Resolve the active organisation id from cookie (preferred) or X-Org-Id header."""
    raw = org_id or x_org_id
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Organisation not selected",
        )
    try:
        return uuid.UUID(raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Organisation not selected",
        ) from exc


async def get_current_org(
    resolved_org_id: uuid.UUID = Depends(get_org_id),
    db: AsyncSession = Depends(get_db),
) -> Organisation:
    """Return the active Organisation, resolved from cookie or X-Org-Id header.

    Raises 400 if no org identifier is present.
    Raises 403 if the org does not exist or is disabled.
    """
    org = await db.get(Organisation, resolved_org_id)
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organisation not found",
        )
    if not org.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organisation is disabled",
        )
    return org


async def get_org_member(
    user: User = Depends(get_current_user),
    org: Organisation = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> OrgMember:
    """Return the current user's membership row in the active organisation.

    Super admins receive a virtual member with role=AUTH0_SUPER_ADMIN_ROLE_NAME
    so they bypass the membership check while keeping the same return type.
    Org existence and active status are already guaranteed by get_current_org.
    Raises 403 if a non-super-admin user is not a member.
    """
    if user.is_super_admin:
        # Transient — never persisted. Carries org_id so handlers can scope queries.
        return OrgMember(
            user_id=user.id,
            org_id=org.id,
            role=get_settings().AUTH0_SUPER_ADMIN_ROLE_NAME,
        )

    member = await db.scalar(
        select(OrgMember).where(
            OrgMember.user_id == user.id,
            OrgMember.org_id == org.id,
        )
    )
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this organisation",
        )
    return member


async def require_super_admin(user: User = Depends(get_current_user)) -> User:
    """Dependency that restricts a route to super admins only."""
    if not user.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin access required",
        )
    return user


def require_org_member_role(*allowed_roles: str) -> Callable[..., Awaitable[OrgMember]]:
    """Tenant-scoped role guard for the active org (resolved from cookie or X-Org-Id).

    Wraps `get_org_member`, so the caller is already proven to be a member of the
    active organisation (or a super admin acting through it) before this guard
    runs. This dependency only enforces the role list — it cannot leak across
    org boundaries because membership and org-id are bound together upstream.
    """
    if not allowed_roles:
        raise RuntimeError("require_org_member_role requires at least one allowed role")

    async def guard(member: OrgMember = Depends(get_org_member)) -> OrgMember:
        if member.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(allowed_roles)}",
            )
        return member

    return guard


async def get_org_by_slug(
    org_slug: str = Path(...),
    db: AsyncSession = Depends(get_db),
) -> Organisation:
    """Resolve the active Organisation from the `{org_slug}` path parameter.

    Symmetric with `get_current_org`, which resolves from cookie / X-Org-Id.
    Raises 404 if the slug doesn't exist; 403 if the org is disabled.
    """
    org = await db.scalar(select(Organisation).where(Organisation.slug == org_slug))
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organisation not found",
        )
    if not org.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organisation is disabled",
        )
    return org


def require_org_role(*allowed_roles: str) -> Callable[..., Awaitable[OrgMember]]:
    """Slug-based org-membership + role guard. User-only (M2M has no org membership).

    Super admins are granted a virtual `OrgMember` for the addressed org so they
    bypass the membership check while still being subject to role-list enforcement
    — i.e. `super_admin` must appear in `allowed_roles` for super admins to pass.
    """
    if not allowed_roles:
        raise RuntimeError("require_org_role requires at least one allowed role")

    async def guard(
        org: Organisation = Depends(get_org_by_slug),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> OrgMember:
        if user.is_super_admin:
            sa_role = get_settings().AUTH0_SUPER_ADMIN_ROLE_NAME
            if sa_role in allowed_roles:
                # Transient — never persisted. Mirrors get_org_member's super-admin path.
                return OrgMember(user_id=user.id, org_id=org.id, role=sa_role)

        member = await db.scalar(
            select(OrgMember).where(
                OrgMember.user_id == user.id,
                OrgMember.org_id == org.id,
            )
        )
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organisation",
            )
        if member.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(allowed_roles)}",
            )
        return member

    return guard
