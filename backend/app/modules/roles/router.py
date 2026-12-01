from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.auth import require_permissions
from app.core.container import provide
from app.modules.roles.permissions import ROLES_READ
from app.modules.roles.public import RolesPort, RoleView

admin_router = APIRouter(prefix="/roles", tags=["admin: roles"])

RolesDep = Annotated[RolesPort, Depends(provide(RolesPort))]


@admin_router.get(
    "", response_model=list[RoleView], dependencies=[Depends(require_permissions(ROLES_READ))]
)
async def list_roles(roles: RolesDep) -> list[RoleView]:
    return await roles.list_roles()
