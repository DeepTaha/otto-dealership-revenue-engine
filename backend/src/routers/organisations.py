import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.jwt import TokenPayload
from src.db import get_db
from src.deps.auth import (
    Principal,
    ServiceIdentity,
    get_current_org,
    get_current_user,
    get_org_member,
    get_principal,
    require_permission,
    require_super_admin,
)
from src.models import Organisation, OrgMember, User

router = APIRouter()

SLUG_PATTERN = r"^[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?$"

SlugStr = Annotated[
    str,
    StringConstraints(pattern=SLUG_PATTERN, min_length=1, max_length=100),
]


class OrganisationListItem(BaseModel):
    id: uuid.UUID
    name: str

    model_config = {"from_attributes": True}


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


@router.get("/organisations", response_model=list[OrganisationListItem])
async def list_all_organisations(
    _: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
) -> list[OrganisationListItem]:
    """Super admin: list every organisation regardless of membership or active status."""
    orgs = (await db.scalars(select(Organisation).order_by(Organisation.name))).all()
    return orgs


@router.post("/orgs", status_code=status.HTTP_201_CREATED, response_model=OrganisationResponse)
async def create_organisation(
    body: OrganisationCreate,
    user: User = Depends(get_current_user),
    _perm: TokenPayload = Depends(require_permission("create:orgs")),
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
