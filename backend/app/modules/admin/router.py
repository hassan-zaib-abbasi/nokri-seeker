from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core.auth import CurrentPrincipal, require_permissions
from app.core.container import provide
from app.core.modules import PermissionCatalog
from app.core.pagination import Page, PageParamsDep
from app.modules.admin.permissions import USERS_MANAGE, USERS_READ
from app.modules.admin.schemas import (
    AdminOverview,
    CreatedUserResponse,
    CreateUserRequest,
    PermissionView,
    ResetPasswordRequest,
    ResetPasswordResponse,
    UpdateUserRequest,
    UserActivity,
)
from app.modules.admin.service import AdminUsersService
from app.modules.users.public import UserFilters, UsersPort, UserStatus, UserView

router = APIRouter(tags=["admin"])

AdminDep = Annotated[AdminUsersService, Depends(provide(AdminUsersService))]
UsersDep = Annotated[UsersPort, Depends(provide(UsersPort))]
CatalogDep = Annotated[PermissionCatalog, Depends(provide(PermissionCatalog))]

can_read = [Depends(require_permissions(USERS_READ))]
can_manage = [Depends(require_permissions(USERS_MANAGE))]


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/overview", response_model=AdminOverview, dependencies=can_read)
async def overview(admin: AdminDep) -> AdminOverview:
    return await admin.overview()


@router.get("/permissions", response_model=list[PermissionView], dependencies=can_read)
async def list_permissions(catalog: CatalogDep) -> list[PermissionView]:
    return [PermissionView(key=p.key, description=p.description) for p in catalog.permissions]


@router.get("/users", response_model=Page[UserView], dependencies=can_read)
async def list_users(
    users: UsersDep,
    params: PageParamsDep,
    search: Annotated[str | None, Query(max_length=200)] = None,
    user_status: Annotated[UserStatus | None, Query(alias="status")] = None,
    role: Annotated[str | None, Query()] = None,
) -> Page[UserView]:
    return await users.list(UserFilters(search=search, status=user_status, role=role), params)


@router.post(
    "/users",
    response_model=CreatedUserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=can_manage,
)
async def create_user(
    body: CreateUserRequest, request: Request, principal: CurrentPrincipal, admin: AdminDep
) -> CreatedUserResponse:
    return await admin.create(principal, body, _ip(request))


@router.get("/users/{user_id}", response_model=UserView, dependencies=can_read)
async def get_user(user_id: str, users: UsersDep) -> UserView:
    return await users.get(user_id)


@router.get("/users/{user_id}/activity", response_model=UserActivity, dependencies=can_read)
async def user_activity(user_id: str, admin: AdminDep) -> UserActivity:
    return await admin.activity(user_id)


@router.patch("/users/{user_id}", response_model=UserView, dependencies=can_manage)
async def update_user(
    user_id: str,
    body: UpdateUserRequest,
    request: Request,
    principal: CurrentPrincipal,
    admin: AdminDep,
) -> UserView:
    return await admin.update(principal, user_id, body, _ip(request))


@router.post("/users/{user_id}/disable", response_model=UserView, dependencies=can_manage)
async def disable_user(
    user_id: str, request: Request, principal: CurrentPrincipal, admin: AdminDep
) -> UserView:
    return await admin.set_status(principal, user_id, UserStatus.DISABLED, _ip(request))


@router.post("/users/{user_id}/enable", response_model=UserView, dependencies=can_manage)
async def enable_user(
    user_id: str, request: Request, principal: CurrentPrincipal, admin: AdminDep
) -> UserView:
    return await admin.set_status(principal, user_id, UserStatus.ACTIVE, _ip(request))


@router.post(
    "/users/{user_id}/reset-password",
    response_model=ResetPasswordResponse,
    dependencies=can_manage,
)
async def reset_password(
    user_id: str,
    body: ResetPasswordRequest,
    request: Request,
    principal: CurrentPrincipal,
    admin: AdminDep,
) -> ResetPasswordResponse:
    temporary = await admin.reset_password(principal, user_id, body, _ip(request))
    return ResetPasswordResponse(temporary_password=temporary)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=can_manage)
async def delete_user(
    user_id: str, request: Request, principal: CurrentPrincipal, admin: AdminDep
) -> Response:
    await admin.delete(principal, user_id, _ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
