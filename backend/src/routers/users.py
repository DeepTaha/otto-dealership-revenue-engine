from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import get_db
from src.deps.auth import require_org_role
from src.models import OrgMember
from src.repos.users import UserRepo
from src.schemas.users import CreateUserRequest, CreateUserResponse, UserRole
from src.services.auth0_management import Auth0ManagementClient, get_auth0_client
from src.services.users import UserInvitationError, UserInvitationService

router = APIRouter()

AUTH0_ROLE_IDS: dict[UserRole, str] = {}


def configure_role_map(admin: str, editor: str, viewer: str) -> None:
    AUTH0_ROLE_IDS["admin"] = admin
    AUTH0_ROLE_IDS["editor"] = editor
    AUTH0_ROLE_IDS["viewer"] = viewer


@router.post(
    "/orgs/{org_slug}/users",
    response_model=CreateUserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_user(
    org_slug: str,
    body: CreateUserRequest,
    member: OrgMember = Depends(require_org_role("admin")),
    db: AsyncSession = Depends(get_db),
    auth0: Auth0ManagementClient = Depends(get_auth0_client),
) -> CreateUserResponse:
    service = UserInvitationService(repo=UserRepo(db), auth0=auth0, role_ids=AUTH0_ROLE_IDS)
    try:
        return await service.invite_user(body=body, member=member)
    except UserInvitationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
