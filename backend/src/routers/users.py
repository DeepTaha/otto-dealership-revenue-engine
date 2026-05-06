import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import get_db
from src.deps.auth import (
    get_current_org,
    get_org_by_slug,
    get_org_member,
    require_org_member_role,
    require_org_role,
)
from src.models import Organisation, OrgMember, User
from src.repos.users import UserRepo
from src.services.auth0_management import (
    Auth0ConflictError,
    Auth0Error,
    Auth0ManagementClient,
    Auth0NotFoundError,
    get_auth0_client,
)
from src.services.users import UserService

router = APIRouter()
logger = logging.getLogger(__name__)

Role = Literal["admin", "editor", "viewer"]


class CreateUserRequest(BaseModel):
    email: EmailStr
    display_name: str
    role: Role

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("display_name", mode="before")
    @classmethod
    def strip_display_name(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v


class InviteResponse(BaseModel):
    status: Literal["invited"] = "invited"
    email: EmailStr
    auth0_sub: str
    user_id: uuid.UUID
    password_email_sent: bool


class UpdateUserRequest(BaseModel):
    role: Role | None = None
    display_name: str | None = None
    email: EmailStr | None = None
    avatar_url: str | None = None
    is_active: bool | None = None


class UpdateUserProfileRequest(BaseModel):
    email: EmailStr | None = None
    display_name: str | None = None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v


class UpdateMyProfileRequest(BaseModel):
    display_name: str | None = None
    avatar_url: str | None = None


class MemberResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str | None
    avatar_url: str | None
    is_active: bool
    role: str
    invited_by: uuid.UUID | None
    joined_at: datetime
    last_synced_at: datetime | None


def _to_member_response(user: User, member: OrgMember) -> MemberResponse:
    return MemberResponse(
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        is_active=user.is_active,
        role=member.role,
        invited_by=member.invited_by,
        joined_at=member.joined_at,
        last_synced_at=user.last_synced_at,
    )


async def _count_admins(db: AsyncSession, org_id: uuid.UUID) -> int:
    return (
        await db.scalar(
            select(func.count())
            .select_from(OrgMember)
            .where(OrgMember.org_id == org_id, OrgMember.role == "admin")
        )
    ) or 0


AUTH0_ROLE_IDS: dict[str, str] = {}


# Org-admin role guard — used on every user-management endpoint so the rule
# "admin manages users only within their own org" lives in the route signature.
# Membership is bound to the active org by `get_org_member`, so this guard
# cannot leak across org boundaries.
require_org_admin = require_org_member_role("admin", "super_admin")


def configure_role_map(admin: str, editor: str, viewer: str) -> None:
    missing = [
        name for name, val in (("admin", admin), ("editor", editor), ("viewer", viewer)) if not val
    ]
    if missing:
        raise RuntimeError(f"Auth0 role IDs not configured for: {', '.join(missing)}")
    AUTH0_ROLE_IDS["admin"] = admin
    AUTH0_ROLE_IDS["editor"] = editor
    AUTH0_ROLE_IDS["viewer"] = viewer
    logger.info("Auth0 role map loaded: admin=%s editor=%s viewer=%s", admin, editor, viewer)


async def _rollback_auth0_user(
    auth0: Auth0ManagementClient,
    auth0_sub: str,
    email: str,
    reason: str,
    original_error: Exception,
) -> bool:
    """Best-effort cleanup of an orphaned Auth0 user when a later phase fails."""
    try:
        await auth0.delete_user(auth0_sub)
        logger.info(
            "Rolled back Auth0 user after %s: auth0_sub=%s email=%s",
            reason,
            auth0_sub,
            email,
        )
        return True
    except Auth0Error as cleanup_exc:
        logger.critical(
            "AUTH0_ORPHAN auth0_sub=%s email=%s reason=%r original_error=%r "
            "rollback_error=%r — manual cleanup required",
            auth0_sub,
            email,
            reason,
            original_error,
            cleanup_exc,
        )
        return False


@dataclass
class _PatchState:
    """Originals + side-effect flags so Auth0 can be reverted if a later step
    fails, keeping Auth0 and DB in lockstep."""

    auth0_sub: str
    orig_email: str
    orig_name: str | None
    orig_role: str
    new_role: str | None = None
    email_pushed: bool = False
    name_pushed: bool = False
    role_sync_attempted: bool = False


async def _set_auth0_app_role(auth0: Auth0ManagementClient, auth0_sub: str, role: str) -> None:
    """Set the user's app role on Auth0 to exactly `role`.

    Removes any of admin/editor/viewer first (idempotent — self-heals legacy
    drift where Auth0 holds a stale role from before role-sync existed), then
    assigns `role`. Other (non-app) Auth0 roles are not touched."""
    await auth0.remove_roles(auth0_sub, list(AUTH0_ROLE_IDS.values()))
    await auth0.assign_role(auth0_sub, AUTH0_ROLE_IDS[role])


async def _undo_patch_auth0_changes(
    auth0: Auth0ManagementClient, state: _PatchState, *, reason: str
) -> None:
    """Best-effort reversal of Auth0 mutations performed during a failed PATCH.
    Logs CRITICAL on each compensation failure so on-call can reconcile."""

    def _critical(step: str, exc: Exception, **extra: object) -> None:
        logger.critical(
            "AUTH0_DRIFT auth0_sub=%s reason=%s step=%s error=%r extra=%r "
            "— manual cleanup required",
            state.auth0_sub,
            reason,
            step,
            exc,
            extra,
        )

    if state.role_sync_attempted:
        try:
            await _set_auth0_app_role(auth0, state.auth0_sub, state.orig_role)
        except Auth0Error as exc:
            _critical("restore-role", exc, role=state.orig_role)
    if state.email_pushed or state.name_pushed:
        try:
            await auth0.update_user(
                state.auth0_sub,
                email=state.orig_email if state.email_pushed else None,
                name=state.orig_name if state.name_pushed else None,
            )
        except Auth0Error as exc:
            _critical("restore-profile", exc)


@router.post(
    "/users",
    status_code=status.HTTP_201_CREATED,
    response_model=InviteResponse,
)
async def create_user(
    body: CreateUserRequest,
    current_org: Organisation = Depends(get_current_org),
    member: OrgMember = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> InviteResponse:
    return await _create_user_impl(
        body=body, current_org=current_org, member=member, db=db, auth0=auth0
    )


async def _create_user_impl(
    *,
    body: CreateUserRequest,
    current_org: Organisation,
    member: OrgMember,
    db: AsyncSession,
    auth0: Auth0ManagementClient,
) -> InviteResponse:
    role_id = AUTH0_ROLE_IDS[body.role]

    if await UserRepo(db).get_by_email(body.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists",
        )

    # Phase 1 — create the Auth0 user
    try:
        auth0_user = await auth0.create_user(email=body.email, name=body.display_name)
    except Auth0ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists in Auth0",
        ) from exc
    except Auth0Error as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Auth0 user creation failed: {exc}",
        ) from exc

    auth0_sub: str = auth0_user["user_id"]

    # Phase 2 — assign the Auth0 role
    try:
        await auth0.assign_role(auth0_sub, role_id)
    except Auth0Error as exc:
        cleaned = await _rollback_auth0_user(
            auth0, auth0_sub, body.email, "assign_role failed", exc
        )
        detail = f"Auth0 role assignment failed: {exc}"
        if not cleaned:
            detail += f" (orphaned auth0_sub={auth0_sub} — manual cleanup required)"
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=detail) from exc

    # Phase 3 — atomic DB write
    try:
        user = User(
            auth0_sub=auth0_sub,
            email=body.email,
            display_name=body.display_name,
        )
        db.add(user)
        await db.flush()
        db.add(
            OrgMember(
                user_id=user.id,
                org_id=current_org.id,
                role=body.role,
                invited_by=member.user_id,
            )
        )
        await db.commit()
        new_user_id = user.id
    except Exception as exc:
        await db.rollback()
        cleaned = await _rollback_auth0_user(auth0, auth0_sub, body.email, "db_write failed", exc)
        detail = f"User creation failed during DB write: {exc}"
        if not cleaned:
            detail += f" (orphaned auth0_sub={auth0_sub} — manual cleanup required)"
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=detail
        ) from exc

    # Phase 4 — send password-setup email (non-fatal)
    password_email_sent = True
    try:
        await auth0.send_password_setup_email(auth0_sub)
    except Auth0Error as exc:
        password_email_sent = False
        logger.warning(
            "Password-setup email failed for auth0_sub=%s email=%s: %s "
            "(account is fully created; admin can resend)",
            auth0_sub,
            body.email,
            exc,
        )

    return InviteResponse(
        email=body.email,
        auth0_sub=auth0_sub,
        user_id=new_user_id,
        password_email_sent=password_email_sent,
    )


@router.get("/users", response_model=list[MemberResponse])
async def list_org_members(
    current_org: Organisation = Depends(get_current_org),
    member: OrgMember = Depends(get_org_member),
    db: AsyncSession = Depends(get_db),
) -> list[MemberResponse]:
    return await _list_org_members_impl(org_id=current_org.id, db=db)


async def _list_org_members_impl(*, org_id: uuid.UUID, db: AsyncSession) -> list[MemberResponse]:
    """Return the org's members. Super admins are excluded explicitly.

    Super admins are a platform-level role and never belong to org_members,
    so the inner join already hides them. The `is_super_admin` filter is
    defensive: if data drift ever puts a super admin into org_members
    (legacy migration, manual insert), they still won't leak into a tenant's
    user roster.
    """
    rows = (
        await db.execute(
            select(User, OrgMember)
            .join(OrgMember, OrgMember.user_id == User.id)
            .where(
                OrgMember.org_id == org_id,
                User.is_super_admin.is_(False),
            )
            .order_by(User.created_at)
        )
    ).all()
    return [_to_member_response(user, om) for user, om in rows]


@router.patch("/users/me", response_model=MemberResponse)
async def update_my_profile(
    body: UpdateMyProfileRequest,
    current_org: Organisation = Depends(get_current_org),
    member: OrgMember = Depends(get_org_member),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> MemberResponse:
    user = await db.get(User, member.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if body.display_name is not None:
        try:
            await auth0.update_user(user.auth0_sub, name=body.display_name)
        except Auth0NotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Auth0 user not found: {exc}",
            ) from exc
        except Auth0Error as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Auth0 update failed: {exc}",
            ) from exc
        user.display_name = body.display_name

    if body.avatar_url is not None:
        user.avatar_url = body.avatar_url or None

    await db.commit()
    await db.refresh(user)
    return _to_member_response(user, member)


@router.put("/users/{user_id}", response_model=MemberResponse)
async def update_user_profile(
    user_id: uuid.UUID,
    body: UpdateUserProfileRequest,
    current_org: Organisation = Depends(get_current_org),
    member: OrgMember = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> MemberResponse:
    return await _update_user_profile_impl(
        user_id=user_id, body=body, current_org=current_org, db=db, auth0=auth0
    )


async def _update_user_profile_impl(
    *,
    user_id: uuid.UUID,
    body: UpdateUserProfileRequest,
    current_org: Organisation,
    db: AsyncSession,
    auth0: Auth0ManagementClient,
) -> MemberResponse:
    target_member = await db.scalar(
        select(OrgMember).where(
            OrgMember.org_id == current_org.id,
            OrgMember.user_id == user_id,
        )
    )
    if not target_member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this organisation",
        )

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    service = UserService(repo=UserRepo(db), auth0=auth0)
    try:
        updated_user = await service.update_user(
            user,
            email=str(body.email) if body.email is not None else None,
            display_name=body.display_name,
        )
    except Auth0NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Auth0 user not found: {exc}",
        ) from exc
    except Auth0Error as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Auth0 update failed: {exc}",
        ) from exc

    return _to_member_response(updated_user, target_member)


@router.patch("/users/{user_id}", response_model=MemberResponse)
async def update_user(
    user_id: uuid.UUID,
    body: UpdateUserRequest,
    current_org: Organisation = Depends(get_current_org),
    member: OrgMember = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> MemberResponse:
    return await _update_user_impl(
        user_id=user_id,
        body=body,
        current_org=current_org,
        member=member,
        db=db,
        auth0=auth0,
    )


async def _update_user_impl(
    *,
    user_id: uuid.UUID,
    body: UpdateUserRequest,
    current_org: Organisation,
    member: OrgMember,
    db: AsyncSession,
    auth0: Auth0ManagementClient,
) -> MemberResponse:
    target_member = await db.scalar(
        select(OrgMember).where(
            OrgMember.org_id == current_org.id,
            OrgMember.user_id == user_id,
        )
    )
    if not target_member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this organisation",
        )

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Capture originals so Auth0 can be reverted if a later step fails.
    state = _PatchState(
        auth0_sub=user.auth0_sub,
        orig_email=user.email,
        orig_name=user.display_name,
        orig_role=target_member.role,
    )

    needs_db_update = False
    auth0_email: str | None = None
    auth0_name: str | None = None
    needs_auth0_update = False

    # Stage role change (mirrored to Auth0 below)
    if body.role is not None and target_member.role != body.role:
        if member.user_id == user_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You cannot change your own role",
            )
        if (
            target_member.role == "admin"
            and body.role != "admin"
            and await _count_admins(db, member.org_id) <= 1
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot demote the last admin of this organisation",
            )
        target_member.role = body.role
        state.new_role = body.role
        needs_db_update = True

    # Update user profile fields (both Auth0 and local DB)
    if body.display_name is not None and user.display_name != body.display_name:
        user.display_name = body.display_name
        auth0_name = body.display_name
        needs_db_update = True
        needs_auth0_update = True

    if body.email is not None and user.email != body.email:
        user.email = body.email
        auth0_email = body.email
        needs_db_update = True
        needs_auth0_update = True

    if body.avatar_url is not None and user.avatar_url != body.avatar_url:
        user.avatar_url = body.avatar_url
        needs_db_update = True

    if body.is_active is not None and user.is_active != body.is_active:
        user.is_active = body.is_active
        needs_db_update = True

    # Update Auth0 first if needed
    if needs_auth0_update:
        try:
            await auth0.update_user(
                user.auth0_sub,
                email=auth0_email,
                name=auth0_name,
            )
        except Auth0NotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Auth0 user not found: {exc}",
            ) from exc
        except Auth0Error as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Auth0 update failed: {exc}",
            ) from exc

    # Update local database if needed
    if needs_db_update:
        await db.commit()
        await db.refresh(user)
        await db.refresh(target_member)

    return _to_member_response(user, target_member)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    current_org: Organisation = Depends(get_current_org),
    member: OrgMember = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> Response:
    return await _delete_user_impl(user_id=user_id, current_org=current_org, db=db, auth0=auth0)


async def _delete_user_impl(
    *,
    user_id: uuid.UUID,
    current_org: Organisation,
    db: AsyncSession,
    auth0: Auth0ManagementClient,
) -> Response:
    target_member = await db.scalar(
        select(OrgMember).where(
            OrgMember.org_id == current_org.id,
            OrgMember.user_id == user_id,
        )
    )
    if not target_member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this organisation",
        )

    if target_member.role == "admin" and await _count_admins(db, current_org.id) <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot remove the last admin of this organisation",
        )

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    service = UserService(repo=UserRepo(db), auth0=auth0)
    try:
        await service.delete_user(user)
    except Auth0Error as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Auth0 deletion failed: {exc}",
        ) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Slug-based router — same handlers exposed under /orgs/{org_slug}/users[...]
# Uses require_org_role('admin') for write endpoints so org membership AND role
# are enforced at the route signature. Cross-org attempts cannot bypass this:
# require_org_role binds the membership lookup to {org_slug}, returning 403 if
# the caller is not a member.
# ---------------------------------------------------------------------------

slug_router = APIRouter(prefix="/orgs/{org_slug}", tags=["Users"])

_require_slug_admin = require_org_role("admin", "super_admin")
_require_slug_member = require_org_role("admin", "editor", "viewer", "super_admin")


@slug_router.post(
    "/users",
    status_code=status.HTTP_201_CREATED,
    response_model=InviteResponse,
)
async def create_user_in_org(
    body: CreateUserRequest,
    org: Organisation = Depends(get_org_by_slug),
    member: OrgMember = Depends(_require_slug_admin),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> InviteResponse:
    return await _create_user_impl(body=body, current_org=org, member=member, db=db, auth0=auth0)


@slug_router.get("/users", response_model=list[MemberResponse])
async def list_users_in_org(
    org: Organisation = Depends(get_org_by_slug),
    _member: OrgMember = Depends(_require_slug_member),
    db: AsyncSession = Depends(get_db),
) -> list[MemberResponse]:
    return await _list_org_members_impl(org_id=org.id, db=db)


@slug_router.put("/users/{user_id}", response_model=MemberResponse)
async def update_user_profile_in_org(
    user_id: uuid.UUID,
    body: UpdateUserProfileRequest,
    org: Organisation = Depends(get_org_by_slug),
    _member: OrgMember = Depends(_require_slug_admin),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> MemberResponse:
    return await _update_user_profile_impl(
        user_id=user_id, body=body, current_org=org, db=db, auth0=auth0
    )


@slug_router.patch("/users/{user_id}", response_model=MemberResponse)
async def update_user_in_org(
    user_id: uuid.UUID,
    body: UpdateUserRequest,
    org: Organisation = Depends(get_org_by_slug),
    member: OrgMember = Depends(_require_slug_admin),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> MemberResponse:
    return await _update_user_impl(
        user_id=user_id,
        body=body,
        current_org=org,
        member=member,
        db=db,
        auth0=auth0,
    )


@slug_router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_in_org(
    user_id: uuid.UUID,
    org: Organisation = Depends(get_org_by_slug),
    _member: OrgMember = Depends(_require_slug_admin),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> Response:
    return await _delete_user_impl(user_id=user_id, current_org=org, db=db, auth0=auth0)
