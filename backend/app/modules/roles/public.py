from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel


class RoleView(BaseModel):
    key: str
    name: str
    description: str
    permissions: list[str]
    is_system: bool


class RolesPort(Protocol):
    async def list_roles(self) -> list[RoleView]: ...

    async def permissions_for(self, role_keys: Sequence[str]) -> frozenset[str]: ...

    async def ensure_exist(self, role_keys: Sequence[str]) -> None: ...

    async def seed(self) -> int: ...
