import logging
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import get_db
from src.deps.auth import require_org_role
from src.repos.users import UserRepo
from src.schemas.users import CreateUserRequest, CreateUserResponse, UserRole
from src.services.users import UserInvitationError, UserInvitationService
from src.models import OrgMember, User
from src.services.auth0_management import (
    Auth0ConflictError,
    Auth0Error,
    Auth0ManagementClient,
    get_auth0_client,
)

router = APIRouter()
logger = logging.getLogger(__name__)

Role = Literal["admin", "editor", "viewer"]


class CreateUserRequest(BaseModel):
    email: EmailStr
    display_name: str
    role: Role


class InviteResponse(BaseModel):
    status: Literal["invited"] = "invited"
    email: EmailStr
    auth0_sub: str
    user_id: uuid.UUID
    password_email_sent: bool


class UpdateMemberRoleRequest(BaseModel):
    role: Role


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


def configure_role_map(admin: str, editor: str, viewer: str) -> None:
    missing = [name for name, val in (("admin", admin), ("editor", editor), ("viewer", viewer)) if not val]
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
    """Best-effort cleanup of an orphaned Auth0 user when a later phase fails.

    Returns True if the Auth0 user was deleted, False if cleanup itself failed
    (in which case the orphan is logged at CRITICAL with all context for ops).
    """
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


@router.post(
    "/orgs/{org_slug}/users",
    status_code=status.HTTP_201_CREATED,
    response_model=InviteResponse,
)
async def create_user(
    org_slug: str,
    body: CreateUserRequest,
    member: OrgMember = Depends(require_org_role("admin")),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> CreateUserResponse:
    service = UserInvitationService(repo=UserRepo(db), auth0=auth0, role_ids=AUTH0_ROLE_IDS)
):
    role_id = AUTH0_ROLE_IDS[body.role]

    # Phase 1 — create the Auth0 user. If this fails, nothing was created.
    try:
        return await service.invite_user(body=body, member=member)
    except UserInvitationError as exc:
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

    # Phase 2 — assign the Auth0 role. On failure, roll back the Auth0 user.
    try:
        await auth0.assign_role(auth0_sub, role_id)
    except Auth0Error as exc:
        cleaned = await _rollback_auth0_user(auth0, auth0_sub, body.email, "assign_role failed", exc)
        detail = f"Auth0 role assignment failed: {exc}"
        if not cleaned:
            detail += f" (orphaned auth0_sub={auth0_sub} — manual cleanup required)"
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=detail) from exc

    # Phase 3 — atomic DB write. The dep that resolved `member` already
    # autobegan a transaction on this session, so flush+commit (not begin())
    # is the correct primitive here. Both INSERTs land in the same transaction.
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
                org_id=member.org_id,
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
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=detail) from exc

    # Phase 4 — send password-setup email. Non-fatal: a successful invite that
    # just needs an email resend is better than rolling back a working account.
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


@router.get("/orgs/{org_slug}/users", response_model=list[MemberResponse])
async def list_org_members(
    member: OrgMember = Depends(require_org_role("admin", "editor", "viewer")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(User, OrgMember)
            .join(OrgMember, OrgMember.user_id == User.id)
            .where(OrgMember.org_id == member.org_id)
            .order_by(User.created_at)
        )
    ).all()
    return [_to_member_response(user, om) for user, om in rows]


@router.patch("/orgs/{org_slug}/users/{user_id}", response_model=MemberResponse)
async def update_member_role(
    user_id: uuid.UUID,
    body: UpdateMemberRoleRequest,
    member: OrgMember = Depends(require_org_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    target = await db.scalar(
        select(OrgMember).where(
            OrgMember.org_id == member.org_id,
            OrgMember.user_id == user_id,
        )
    )
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this organisation",
        )

    if target.role == body.role:
        user = await db.get(User, user_id)
        return _to_member_response(user, target)

    if target.role == "admin" and body.role != "admin":
        if await _count_admins(db, member.org_id) <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot demote the last admin of this organisation",
            )

    target.role = body.role
    await db.commit()
    user = await db.get(User, user_id)
    return _to_member_response(user, target)


@router.delete("/orgs/{org_slug}/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_org_member(
    user_id: uuid.UUID,
    member: OrgMember = Depends(require_org_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    target = await db.scalar(
        select(OrgMember).where(
            OrgMember.org_id == member.org_id,
            OrgMember.user_id == user_id,
        )
    )
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this organisation",
        )

    if target.role == "admin" and await _count_admins(db, member.org_id) <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot remove the last admin of this organisation",
        )

    await db.delete(target)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
