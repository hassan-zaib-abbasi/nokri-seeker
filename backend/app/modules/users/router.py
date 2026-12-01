from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.auth import CurrentPrincipal, Principal, PrincipalPendingPasswordChange
from app.core.container import provide
from app.modules.users.public import UserChanges, UsersPort
from app.modules.users.schemas import MeView, UpdateMeRequest

router = APIRouter(prefix="/users", tags=["users"])

UsersDep = Annotated[UsersPort, Depends(provide(UsersPort))]


async def _me(users: UsersPort, principal: Principal) -> MeView:
    user = await users.get(principal.user_id)
    return MeView(**user.model_dump(), permissions=sorted(principal.permissions))


@router.get("/me", response_model=MeView)
async def get_me(principal: PrincipalPendingPasswordChange, users: UsersDep) -> MeView:
    return await _me(users, principal)


@router.patch("/me", response_model=MeView)
async def update_me(body: UpdateMeRequest, principal: CurrentPrincipal, users: UsersDep) -> MeView:
    await users.update(principal.user_id, UserChanges(full_name=body.full_name))
    return await _me(users, principal)
