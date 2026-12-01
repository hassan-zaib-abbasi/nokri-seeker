from typing import Any

from pydantic import BaseModel, EmailStr, Field

from app.modules.audit.public import AuditEntry
from app.modules.users.public import UserView


class CreateUserRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    roles: list[str] = Field(min_length=1)
    password: str | None = Field(default=None, max_length=1024)
    must_change_password: bool = True


class UpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    roles: list[str] | None = Field(default=None, min_length=1)
    feature_flags: dict[str, bool] | None = None


class ResetPasswordRequest(BaseModel):
    new_password: str | None = Field(default=None, max_length=1024)
    must_change_password: bool = True


class CreatedUserResponse(BaseModel):
    user: UserView
    temporary_password: str | None


class ResetPasswordResponse(BaseModel):
    temporary_password: str | None


class UserActivity(BaseModel):
    user: UserView
    recent_admin_actions: list[AuditEntry]
    sections: dict[str, dict[str, Any]]


class PermissionView(BaseModel):
    key: str
    description: str


class AdminOverview(BaseModel):
    total_users: int
    active_users: int
    disabled_users: int
