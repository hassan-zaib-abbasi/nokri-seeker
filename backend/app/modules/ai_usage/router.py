from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.auth import CurrentPrincipal
from app.core.container import provide
from app.modules.ai_usage.public import QuotaStatus
from app.modules.ai_usage.service import UsageService

router = APIRouter(prefix="/ai-usage", tags=["ai usage"])

UsageDep = Annotated[UsageService, Depends(provide(UsageService))]


@router.get("/me", response_model=QuotaStatus)
async def my_usage(principal: CurrentPrincipal, usage: UsageDep) -> QuotaStatus:
    return await usage.status_for(principal.user_id)
