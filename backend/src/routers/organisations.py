import logging
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import get_db
from src.deps.auth import (
    Principal,
    ServiceIdentity,
    get_current_org,
    get_current_user,
    get_org_member,
    get_principal,
    require_permission_or_super_admin,
    require_super_admin,
)
from src.models import Organisation, OrgMember, User

logger = logging.getLogger(__name__)

router = APIRouter()

SLUG_PATTERN = r"^[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?$"

SlugStr = Annotated[
    str,
    StringConstraints(pattern=SLUG_PATTERN, min_length=1, max_length=100),
]


class OrganisationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: SlugStr


class OrganisationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    is_active: bool | None = None


class OrganisationResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime | None
    role: str | None = None  # caller's role in this org, if known

    model_config = {"from_attributes": True}


def _to_response(org: Organisation, role: str | None = None) -> OrganisationResponse:
    return OrganisationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        is_active=org.is_active,
        created_by=org.created_by,
        created_at=org.created_at,
        updated_at=org.updated_at,
        role=role,
    )


@router.get("/organisations", response_model=list[OrganisationResponse])
async def list_all_organisations(
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
) -> list[OrganisationResponse]:
    """Super admin: list every organisation regardless of membership or active status."""
    orgs = (await db.scalars(select(Organisation).order_by(Organisation.name))).all()
    return [_to_response(org) for org in orgs]


@router.patch("/organisations/{org_id}", response_model=OrganisationResponse)
async def super_admin_update_organisation(
    org_id: uuid.UUID,
    body: OrganisationUpdate,
    actor: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
) -> OrganisationResponse:
    """Super admin: edit any organisation by id, no membership required.

    For org-scoped admins use PATCH /orgs/current instead — that path is
    gated on org-level role and only mutates the active org.
    """
    org = await db.get(Organisation, org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisation not found")
    changed: list[str] = []
    if body.name is not None and org.name != body.name:
        org.name = body.name
        changed.append("name")
    if body.is_active is not None and org.is_active != body.is_active:
        org.is_active = body.is_active
        changed.append("is_active")
    if changed:
        await db.commit()
        await db.refresh(org)
        logger.info(
            "super_admin org_update actor=%s org_id=%s fields=%s",
            actor.id,
            org.id,
            ",".join(changed),
        )
    return _to_response(org)


@router.delete("/organisations/{org_id}", status_code=status.HTTP_204_NO_CONTENT)
async def super_admin_delete_organisation(
    org_id: uuid.UUID,
    actor: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Super admin: soft-delete an organisation (sets is_active=False).

    Hard delete is not exposed: dropping the row would cascade through
    org_members, queue items, calls, etc. and leave dangling tenant data.
    Disabled orgs are 403 from get_current_org and hidden from /orgs."""
    org = await db.get(Organisation, org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisation not found")
    if org.is_active:
        org.is_active = False
        await db.commit()
        logger.info("super_admin org_disable actor=%s org_id=%s", actor.id, org.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/orgs", status_code=status.HTTP_201_CREATED, response_model=OrganisationResponse)
async def create_organisation(
    body: OrganisationCreate,
    user: User = Depends(get_current_user),
    _perm: None = Depends(require_permission_or_super_admin("create:orgs")),
    db: AsyncSession = Depends(get_db),
) -> OrganisationResponse:
    org = Organisation(name=body.name, slug=body.slug, created_by=user.id)
    db.add(org)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Organisation slug already exists",
        ) from exc

    db.add(
        OrgMember(
            user_id=user.id,
            org_id=org.id,
            role="admin",
            invited_by=None,
        )
    )
    await db.commit()
    await db.refresh(org)
    return _to_response(org, role="admin")


@router.get("/orgs", response_model=list[OrganisationResponse])
async def list_organisations(
    principal: Principal = Depends(get_principal),
    db: AsyncSession = Depends(get_db),
) -> list[OrganisationResponse]:
    """List organisations.

    User token → orgs the user is a member of (with their role).
    M2M token  → all active orgs (no per-row role).
    """
    if isinstance(principal, ServiceIdentity):
        orgs = (
            await db.scalars(
                select(Organisation)
                .where(Organisation.is_active.is_(True))
                .order_by(Organisation.created_at)
            )
        ).all()
        return [_to_response(org) for org in orgs]

    rows = (
        await db.execute(
            select(Organisation, OrgMember.role)
            .join(OrgMember, OrgMember.org_id == Organisation.id)
            .where(
                OrgMember.user_id == principal.id,
                Organisation.is_active.is_(True),
            )
            .order_by(Organisation.created_at)
        )
    ).all()
    return [_to_response(org, role=role) for org, role in rows]


@router.get("/orgs/current", response_model=OrganisationResponse)
async def get_organisation(
    current_org: Organisation = Depends(get_current_org),
    member: OrgMember = Depends(get_org_member),
) -> OrganisationResponse:
    # current_org already loaded by get_current_org — no extra DB fetch needed.
    return _to_response(current_org, role=member.role)


@router.patch("/orgs/current", response_model=OrganisationResponse)
async def update_organisation(
    body: OrganisationUpdate,
    current_org: Organisation = Depends(get_current_org),
    member: OrgMember = Depends(get_org_member),
    db: AsyncSession = Depends(get_db),
) -> OrganisationResponse:
    if member.role not in ("admin", "super_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    if body.name is not None:
        current_org.name = body.name
    if body.is_active is not None:
        current_org.is_active = body.is_active
    await db.commit()
    await db.refresh(current_org)
    return _to_response(current_org, role=member.role)
