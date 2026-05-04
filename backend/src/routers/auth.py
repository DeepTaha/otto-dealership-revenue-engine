import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.settings import get_settings
from src.db import get_db
from src.deps.auth import get_current_user
from src.models import Organisation, OrgMember, User

router = APIRouter(tags=["Auth"])


class SwitchOrgRequest(BaseModel):
    org_id: uuid.UUID


class SwitchOrgResponse(BaseModel):
    status: str = "ok"
    org_id: uuid.UUID


@router.post("/auth/switch-org", response_model=SwitchOrgResponse)
async def switch_org(
    body: SwitchOrgRequest,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SwitchOrgResponse:
    org = await db.get(Organisation, body.org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisation not found")
    if not org.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Organisation is disabled"
        )

    if not user.is_super_admin:
        member = await db.scalar(
            select(OrgMember).where(
                OrgMember.user_id == user.id,
                OrgMember.org_id == body.org_id,
            )
        )
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not a member of this organisation",
            )

    settings = get_settings()
    response.set_cookie(
        key="org_id",
        value=str(body.org_id),
        httponly=True,
        secure=settings.APP_ENV == "production",
        samesite="lax",
        path="/",
    )

    return SwitchOrgResponse(org_id=body.org_id)
