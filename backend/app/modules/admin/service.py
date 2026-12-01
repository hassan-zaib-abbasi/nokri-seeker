from typing import Any

from app.core.auth import Principal
from app.core.container import Container
from app.core.errors import ConflictError
from app.core.pagination import PageParams
from app.modules.admin.public import activity_contributors
from app.modules.admin.schemas import (
    AdminOverview,
    CreatedUserResponse,
    CreateUserRequest,
    ResetPasswordRequest,
    UpdateUserRequest,
    UserActivity,
)
from app.modules.audit.public import AuditFilters, AuditPort, AuditRecord
from app.modules.users.public import NewUser, UserChanges, UsersPort, UserStatus, UserView

USER_TARGET = "user"


class AdminUsersService:
    def __init__(
        self,
        users: UsersPort,
        audit: AuditPort,
        container: Container,
        admin_role_key: str,
        recent_actions_limit: int,
    ) -> None:
        self._users = users
        self._audit = audit
        self._container = container
        self._admin_role = admin_role_key
        self._recent_actions_limit = recent_actions_limit

    async def create(
        self, actor: Principal, body: CreateUserRequest, ip: str | None
    ) -> CreatedUserResponse:
        created = await self._users.create(NewUser(**body.model_dump()))
        await self._record(
            actor,
            "user.created",
            created.user.id,
            {"email": created.user.email, "roles": created.user.roles},
            ip,
        )
        return CreatedUserResponse(**created.model_dump())

    async def update(
        self, actor: Principal, user_id: str, body: UpdateUserRequest, ip: str | None
    ) -> UserView:
        before = await self._users.get(user_id)
        if (
            actor.user_id == user_id
            and body.roles is not None
            and self._admin_role in before.roles
            and self._admin_role not in body.roles
        ):
            raise ConflictError("You cannot remove your own admin role", code="self_demotion")
        after = await self._users.update(user_id, UserChanges(**body.model_dump()))
        await self._record(actor, "user.updated", user_id, _diff(before, after, body), ip)
        return after

    async def set_status(
        self, actor: Principal, user_id: str, status: UserStatus, ip: str | None
    ) -> UserView:
        if actor.user_id == user_id and status is UserStatus.DISABLED:
            raise ConflictError("You cannot disable your own account", code="self_disable")
        user = await self._users.set_status(user_id, status)
        action = "user.enabled" if status is UserStatus.ACTIVE else "user.disabled"
        await self._record(actor, action, user_id, {}, ip)
        return user

    async def delete(self, actor: Principal, user_id: str, ip: str | None) -> None:
        if actor.user_id == user_id:
            raise ConflictError("You cannot delete your own account", code="self_delete")
        user = await self._users.get(user_id)
        await self._users.delete(user_id)
        await self._record(actor, "user.deleted", user_id, {"email": user.email}, ip)

    async def reset_password(
        self, actor: Principal, user_id: str, body: ResetPasswordRequest, ip: str | None
    ) -> str | None:
        temporary = await self._users.reset_password(
            user_id, body.new_password, body.must_change_password
        )
        await self._record(
            actor,
            "user.password_reset",
            user_id,
            {"must_change_password": body.must_change_password, "generated": temporary is not None},
            ip,
        )
        return temporary

    async def activity(self, user_id: str) -> UserActivity:
        user = await self._users.get(user_id)
        recent = await self._audit.search(
            AuditFilters(target_type=USER_TARGET, target_id=user_id),
            PageParams(page=1, page_size=self._recent_actions_limit),
        )
        sections: dict[str, dict[str, Any]] = {}
        for key, contributor_cls in activity_contributors.items().items():
            contributor = self._container.resolve(contributor_cls)
            sections[key] = await contributor.summarize(user_id)
        return UserActivity(user=user, recent_admin_actions=recent.items, sections=sections)

    async def overview(self) -> AdminOverview:
        counts = await self._users.count_by_status()
        return AdminOverview(
            total_users=sum(counts.values()),
            active_users=counts[UserStatus.ACTIVE],
            disabled_users=counts[UserStatus.DISABLED],
        )

    async def _record(
        self,
        actor: Principal,
        action: str,
        target_id: str,
        changes: dict[str, Any],
        ip: str | None,
    ) -> None:
        await self._audit.record(
            AuditRecord(
                actor_id=actor.user_id,
                actor_email=actor.email,
                action=action,
                target_type=USER_TARGET,
                target_id=target_id,
                changes=changes,
                ip=ip,
            )
        )


def _diff(before: UserView, after: UserView, body: UpdateUserRequest) -> dict[str, Any]:
    changed: dict[str, Any] = {}
    old, new = before.model_dump(), after.model_dump()
    for field in body.model_dump(exclude_none=True):
        if old[field] != new[field]:
            changed[field] = {"from": old[field], "to": new[field]}
    return changed
