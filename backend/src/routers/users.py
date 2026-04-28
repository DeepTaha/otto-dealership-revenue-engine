from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import get_db
from src.deps.auth import require_org_role
from src.models import OrgMember, User
from src.services.auth0_management import Auth0ManagementClient, get_auth0_client

router = APIRouter()


class CreateUserRequest(BaseModel):
    email: EmailStr
    display_name: str
    role: Literal["admin", "editor", "viewer"]


AUTH0_ROLE_IDS: dict[str, str] = {}


def configure_role_map(admin: str, editor: str, viewer: str) -> None:
    AUTH0_ROLE_IDS["admin"] = admin
    AUTH0_ROLE_IDS["editor"] = editor
    AUTH0_ROLE_IDS["viewer"] = viewer


@router.post("/orgs/{org_slug}/users", status_code=status.HTTP_201_CREATED)
async def create_user(
    org_slug: str,
    body: CreateUserRequest,
    member: OrgMember = Depends(require_org_role("admin")),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
):
    auth0_sub: str | None = None
    try:
        auth0_user = await auth0.create_user(email=body.email, name=body.display_name)
        auth0_sub = auth0_user["user_id"]

        role_id = AUTH0_ROLE_IDS[body.role]
        await auth0.assign_role(auth0_sub, role_id)
        await auth0.send_password_setup_email(auth0_sub)

        async with db.begin():
            user = User(auth0_sub=auth0_sub, email=body.email, display_name=body.display_name)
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

        return {"status": "invited", "email": body.email}
    except Exception as exc:
        if auth0_sub:
            await auth0.delete_user(auth0_sub)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"User creation failed: {exc}",
        ) from exc
