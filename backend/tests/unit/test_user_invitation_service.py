import uuid
from types import SimpleNamespace

import pytest
from src.schemas.users import CreateUserRequest
from src.services.users import UserInvitationError, UserInvitationService


class FakeAuth0:
    def __init__(self) -> None:
        self.deleted: list[str] = []
        self.assigned_roles: list[tuple[str, str]] = []
        self.sent_setup_emails: list[str] = []

    async def create_user(self, *, email: str, name: str) -> dict[str, str]:
        self.created = {"email": email, "name": name}
        return {"user_id": "auth0|new-user"}

    async def assign_role(self, auth0_sub: str, role_id: str) -> None:
        self.assigned_roles.append((auth0_sub, role_id))

    async def send_password_setup_email(self, auth0_sub: str) -> None:
        self.sent_setup_emails.append(auth0_sub)

    async def delete_user(self, auth0_sub: str) -> None:
        self.deleted.append(auth0_sub)


class FakeUserRepo:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.created: dict[str, object] | None = None

    async def create_with_org_membership(self, **kwargs: object) -> object:
        if self.fail:
            raise RuntimeError("database unavailable")
        self.created = kwargs
        return SimpleNamespace(id=uuid.uuid4())


def make_member() -> SimpleNamespace:
    return SimpleNamespace(org_id=uuid.uuid4(), user_id=uuid.uuid4())


@pytest.mark.asyncio
async def test_invite_user_creates_auth0_user_and_local_membership() -> None:
    auth0 = FakeAuth0()
    repo = FakeUserRepo()
    service = UserInvitationService(
        repo=repo,
        auth0=auth0,
        role_ids={"admin": "role-admin", "editor": "role-editor", "viewer": "role-viewer"},
    )
    member = make_member()

    response = await service.invite_user(
        body=CreateUserRequest(
            email="new.user@example.com",
            display_name="New User",
            role="editor",
        ),
        member=member,
    )

    assert response.status == "invited"
    assert response.email == "new.user@example.com"
    assert auth0.created == {"email": "new.user@example.com", "name": "New User"}
    assert auth0.assigned_roles == [("auth0|new-user", "role-editor")]
    assert auth0.sent_setup_emails == ["auth0|new-user"]
    assert auth0.deleted == []
    assert repo.created == {
        "auth0_sub": "auth0|new-user",
        "email": "new.user@example.com",
        "display_name": "New User",
        "org_id": member.org_id,
        "role": "editor",
        "invited_by": member.user_id,
    }


@pytest.mark.asyncio
async def test_invite_user_deletes_auth0_user_when_local_membership_fails() -> None:
    auth0 = FakeAuth0()
    service = UserInvitationService(
        repo=FakeUserRepo(fail=True),
        auth0=auth0,
        role_ids={"admin": "role-admin", "editor": "role-editor", "viewer": "role-viewer"},
    )

    with pytest.raises(UserInvitationError, match="database unavailable"):
        await service.invite_user(
            body=CreateUserRequest(
                email="new.user@example.com",
                display_name="New User",
                role="admin",
            ),
            member=make_member(),
        )

    assert auth0.deleted == ["auth0|new-user"]
