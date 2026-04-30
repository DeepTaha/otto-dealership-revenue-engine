import logging

from src.models import OrgMember, User
from src.repos.users import UserRepo
from src.schemas.users import CreateUserRequest, CreateUserResponse, UserRole
from src.services.auth0_management import Auth0ManagementClient, Auth0NotFoundError

logger = logging.getLogger(__name__)


class UserInvitationError(Exception):
    pass


class UserInvitationService:
    def __init__(
        self,
        *,
        repo: UserRepo,
        auth0: Auth0ManagementClient,
        role_ids: dict[UserRole, str],
    ) -> None:
        self.repo = repo
        self.auth0 = auth0
        self.role_ids = role_ids

    async def invite_user(
        self,
        *,
        body: CreateUserRequest,
        member: OrgMember,
    ) -> CreateUserResponse:
        auth0_sub: str | None = None
        try:
            auth0_user = await self.auth0.create_user(email=body.email, name=body.display_name)
            auth0_sub = str(auth0_user["user_id"])

            role_id = self.role_ids[body.role]
            await self.auth0.assign_role(auth0_sub, role_id)
            await self.auth0.send_password_setup_email(auth0_sub)

            await self.repo.create_with_org_membership(
                auth0_sub=auth0_sub,
                email=body.email,
                display_name=body.display_name,
                org_id=member.org_id,
                role=body.role,
                invited_by=member.user_id,
            )
        except Exception as exc:
            if auth0_sub:
                await self.auth0.delete_user(auth0_sub)
            raise UserInvitationError(f"User creation failed: {exc}") from exc

        return CreateUserResponse(status="invited", email=body.email)


class UserService:
    def __init__(self, *, repo: UserRepo, auth0: Auth0ManagementClient) -> None:
        self.repo = repo
        self.auth0 = auth0

    async def update_user(
        self,
        user: User,
        *,
        email: str | None = None,
        display_name: str | None = None,
    ) -> User:
        """Update Auth0 first (email affects login), then persist to DB."""
        await self.auth0.update_user(user.auth0_sub, email=email, name=display_name)
        try:
            return await self.repo.update(user, email=email, display_name=display_name)
        except Exception as exc:
            logger.critical(
                "DB update failed after Auth0 update succeeded for auth0_sub=%s — "
                "Auth0 and DB are now out of sync: %s",
                user.auth0_sub,
                exc,
            )
            raise

    async def delete_user(self, user: User) -> None:
        """Delete from Auth0 first to prevent logins, then remove from DB."""
        try:
            await self.auth0.delete_user(user.auth0_sub)
        except Auth0NotFoundError:
            logger.warning(
                "Auth0 user auth0_sub=%s not found during deletion; proceeding with DB delete",
                user.auth0_sub,
            )
        logger.info("Deleted auth0_sub=%s from Auth0", user.auth0_sub)
        await self.repo.delete(user)
        logger.info("Deleted auth0_sub=%s from DB", user.auth0_sub)
