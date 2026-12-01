import json
import time
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, TypeAdapter

from app.core.errors import ValidationAppError
from app.modules.roles.public import RoleView
from app.modules.roles.repository import RolesRepository


class RoleSeed(BaseModel):
    key: str
    name: str
    description: str
    permissions: list[str]
    is_system: bool


class RolesService:
    def __init__(
        self, repository: RolesRepository, seed_file: Path, cache_ttl_seconds: int
    ) -> None:
        self._repository = repository
        self._seed_file = seed_file
        self._cache_ttl = cache_ttl_seconds
        self._cache: dict[str, frozenset[str]] = {}
        self._cache_expires_at = 0.0

    async def list_roles(self) -> list[RoleView]:
        return [
            RoleView.model_validate(role, from_attributes=True)
            for role in await self._repository.list_all()
        ]

    async def _role_permissions(self) -> dict[str, frozenset[str]]:
        if time.monotonic() >= self._cache_expires_at:
            roles = await self._repository.list_all()
            self._cache = {role.key: frozenset(role.permissions) for role in roles}
            self._cache_expires_at = time.monotonic() + self._cache_ttl
        return self._cache

    async def permissions_for(self, role_keys: Sequence[str]) -> frozenset[str]:
        catalog = await self._role_permissions()
        return frozenset().union(*(catalog.get(key, frozenset()) for key in role_keys))

    async def ensure_exist(self, role_keys: Sequence[str]) -> None:
        found = {role.key for role in await self._repository.find_by_keys(role_keys)}
        unknown = sorted(set(role_keys) - found)
        if unknown:
            raise ValidationAppError("Unknown roles", code="unknown_roles", details=unknown)

    async def seed(self) -> int:
        seeds = TypeAdapter(list[RoleSeed]).validate_python(
            json.loads(self._seed_file.read_text(encoding="utf-8"))
        )
        created = 0
        for seed in seeds:
            created += await self._repository.insert_if_missing(**seed.model_dump())
        self._cache_expires_at = 0.0
        return created
