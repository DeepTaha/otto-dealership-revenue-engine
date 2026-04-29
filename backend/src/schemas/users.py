from typing import Literal

from pydantic import BaseModel, EmailStr

UserRole = Literal["admin", "editor", "viewer"]


class CreateUserRequest(BaseModel):
    email: EmailStr
    display_name: str
    role: UserRole


class CreateUserResponse(BaseModel):
    status: Literal["invited"]
    email: EmailStr
