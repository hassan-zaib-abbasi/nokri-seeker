from datetime import datetime
from enum import Enum
from typing import Protocol

from pydantic import BaseModel, EmailStr

from app.core.pagination import Page, PageParams


class UserStatus(str, Enum):
    ACTIVE = "active"
    DISABLED = "disabled"


class UserView(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    roles: list[str]
    status: UserStatus
    must_change_password: bool
    feature_flags: dict[str, bool]
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None


class UserIdentity(BaseModel):
    id: str
    email: EmailStr
    roles: list[str]
    status: UserStatus
    token_version: int
    must_change_password: bool
    feature_flags: dict[str, bool]


class NewUser(BaseModel):
    email: EmailStr
    full_name: str
    roles: list[str]
    password: str | None = None
    must_change_password: bool = True


class UserChanges(BaseModel):
    full_name: str | None = None
    roles: list[str] | None = None
    feature_flags: dict[str, bool] | None = None


class UserFilters(BaseModel):
    search: str | None = None
    status: UserStatus | None = None
    role: str | None = None


class CreatedUser(BaseModel):
    user: UserView
    temporary_password: str | None


class UsersPort(Protocol):
    async def get(self, user_id: str) -> UserView: ...

    async def get_identity(self, user_id: str) -> UserIdentity: ...

    async def authenticate(self, email: str, password: str) -> UserIdentity | None: ...

    async def record_login(self, user_id: str) -> None: ...

    async def list(self, filters: UserFilters, params: PageParams) -> Page[UserView]: ...

    async def create(self, data: NewUser) -> CreatedUser: ...

    async def update(self, user_id: str, changes: UserChanges) -> UserView: ...

    async def set_status(self, user_id: str, status: UserStatus) -> UserView: ...

    async def delete(self, user_id: str) -> None: ...

    async def change_password(self, user_id: str, current: str, new: str) -> None: ...

    async def reset_password(
        self, user_id: str, new_password: str | None, must_change: bool
    ) -> str | None: ...

    async def count_by_status(self) -> dict[UserStatus, int]: ...
