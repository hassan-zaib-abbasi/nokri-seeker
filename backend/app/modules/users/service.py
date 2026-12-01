from typing import Any

from app.core.clock import utcnow
from app.core.errors import AuthenticationError, ConflictError
from app.core.events import EventBus
from app.core.pagination import Page, PageParams
from app.core.security.passwords import PasswordHasher, PasswordPolicy
from app.modules.roles.public import RolesPort
from app.modules.users.events import USER_SESSIONS_INVALIDATED
from app.modules.users.models import UserDocument
from app.modules.users.public import (
    CreatedUser,
    NewUser,
    UserChanges,
    UserFilters,
    UserIdentity,
    UserStatus,
    UserView,
)
from app.modules.users.repository import UsersRepository


def _view(user: UserDocument) -> UserView:
    return UserView.model_validate(user, from_attributes=True)


def _identity(user: UserDocument) -> UserIdentity:
    return UserIdentity.model_validate(user, from_attributes=True)


class UsersService:
    def __init__(
        self,
        repository: UsersRepository,
        roles: RolesPort,
        hasher: PasswordHasher,
        policy: PasswordPolicy,
        events: EventBus,
        admin_role_key: str,
        temp_password_length: int,
    ) -> None:
        self._repository = repository
        self._roles = roles
        self._hasher = hasher
        self._policy = policy
        self._events = events
        self._admin_role = admin_role_key
        self._temp_password_length = temp_password_length

    async def get(self, user_id: str) -> UserView:
        return _view(await self._repository.get(user_id))

    async def get_identity(self, user_id: str) -> UserIdentity:
        return _identity(await self._repository.get(user_id))

    async def authenticate(self, email: str, password: str) -> UserIdentity | None:
        user = await self._repository.find_by_email(email)
        if user is None:
            self._hasher.hash(password)  # equalize timing so unknown emails are not detectable
            return None
        if not self._hasher.verify(user.password_hash, password):
            return None
        if self._hasher.needs_rehash(user.password_hash):
            await self._repository.update(user.id, {"password_hash": self._hasher.hash(password)})
        return _identity(user)

    async def record_login(self, user_id: str) -> None:
        await self._repository.update(user_id, {"last_login_at": utcnow()})

    async def list(self, filters: UserFilters, params: PageParams) -> Page[UserView]:
        users, total = await self._repository.search(filters, params)
        return Page(
            items=[_view(u) for u in users],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    async def create(self, data: NewUser) -> CreatedUser:
        await self._roles.ensure_exist(data.roles)
        temporary = None
        password = data.password
        if password is None:
            temporary = password = self._policy.generate(self._temp_password_length)
        else:
            self._policy.enforce(password)
        now = utcnow()
        user = await self._repository.insert(
            {
                "email": data.email,
                "full_name": data.full_name.strip(),
                "password_hash": self._hasher.hash(password),
                "roles": data.roles,
                "status": UserStatus.ACTIVE.value,
                "must_change_password": data.must_change_password or temporary is not None,
                "token_version": 0,
                "feature_flags": {},
                "created_at": now,
                "updated_at": now,
                "last_login_at": None,
                "password_changed_at": now,
            }
        )
        return CreatedUser(user=_view(user), temporary_password=temporary)

    async def update(self, user_id: str, changes: UserChanges) -> UserView:
        current = await self._repository.get(user_id)
        values: dict[str, Any] = changes.model_dump(exclude_none=True)
        roles_changed = changes.roles is not None and set(changes.roles) != set(current.roles)
        if changes.roles is not None:
            await self._roles.ensure_exist(changes.roles)
            if self._admin_role in current.roles and self._admin_role not in changes.roles:
                await self._ensure_other_admin_exists(user_id)
        if "full_name" in values:
            values["full_name"] = values["full_name"].strip()
        user = await self._repository.update(
            user_id, values, increment={"token_version": 1} if roles_changed else None
        )
        if roles_changed:
            await self._invalidate_sessions(user_id)
        return _view(user)

    async def set_status(self, user_id: str, status: UserStatus) -> UserView:
        current = await self._repository.get(user_id)
        if status is UserStatus.DISABLED and self._admin_role in current.roles:
            await self._ensure_other_admin_exists(user_id)
        user = await self._repository.update(
            user_id, {"status": status.value}, increment={"token_version": 1}
        )
        await self._invalidate_sessions(user_id)
        return _view(user)

    async def delete(self, user_id: str) -> None:
        current = await self._repository.get(user_id)
        if self._admin_role in current.roles:
            await self._ensure_other_admin_exists(user_id)
        await self._repository.delete(user_id)
        await self._invalidate_sessions(user_id)

    async def change_password(self, user_id: str, current: str, new: str) -> None:
        user = await self._repository.get(user_id)
        if not self._hasher.verify(user.password_hash, current):
            raise AuthenticationError("Current password is incorrect", code="invalid_password")
        if current == new:
            raise ConflictError(
                "New password must differ from the current one", code="same_password"
            )
        self._policy.enforce(new)
        await self._store_password(user_id, new, must_change=False)

    async def reset_password(
        self, user_id: str, new_password: str | None, must_change: bool
    ) -> str | None:
        await self._repository.get(user_id)
        temporary = None
        if new_password is None:
            temporary = new_password = self._policy.generate(self._temp_password_length)
        else:
            self._policy.enforce(new_password)
        await self._store_password(user_id, new_password, must_change=must_change)
        return temporary

    async def count_by_status(self) -> dict[UserStatus, int]:
        return await self._repository.count_by_status()

    async def _store_password(self, user_id: str, password: str, must_change: bool) -> None:
        await self._repository.update(
            user_id,
            {
                "password_hash": self._hasher.hash(password),
                "must_change_password": must_change,
                "password_changed_at": utcnow(),
            },
            increment={"token_version": 1},
        )
        await self._invalidate_sessions(user_id)

    async def _ensure_other_admin_exists(self, user_id: str) -> None:
        if await self._repository.count_active_with_role(self._admin_role, excluding=user_id) == 0:
            raise ConflictError("At least one active administrator must remain", code="last_admin")

    async def _invalidate_sessions(self, user_id: str) -> None:
        await self._events.publish(USER_SESSIONS_INVALIDATED, user_id=user_id)
