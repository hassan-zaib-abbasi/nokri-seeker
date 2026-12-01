from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from pydantic import BaseModel

from app.core.auth import CurrentPrincipal
from app.core.config import Settings
from app.core.container import provide
from app.core.rate_limit import rate_limit
from app.modules.ai_usage.public import AIUsagePort, QuotaStatus
from app.modules.billing.models import (
    Feature,
    PaymentInfo,
    PlanRequestView,
    PlanView,
    SubscriptionView,
)
from app.modules.billing.service import BillingService

router = APIRouter(prefix="/billing", tags=["billing"])
ServiceDep = Annotated[BillingService, Depends(provide(BillingService))]
UsageDep = Annotated[AIUsagePort, Depends(provide(AIUsagePort))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]


class MyPlan(BaseModel):
    enforced: bool
    subscription: SubscriptionView
    usage: QuotaStatus
    pending_request: PlanRequestView | None
    catalog: list[Feature]


@router.get("/me", response_model=MyPlan)
async def my_plan(principal: CurrentPrincipal, service: ServiceDep, usage: UsageDep) -> MyPlan:
    return MyPlan(
        enforced=service.enabled,
        subscription=await service.subscription(principal.user_id),
        usage=await usage.status_for(principal.user_id),
        pending_request=await service.pending_request(principal.user_id),
        catalog=service.features(),
    )


@router.get("/plans", response_model=list[PlanView])
async def plans(_: CurrentPrincipal, service: ServiceDep) -> list[PlanView]:
    return await service.plans(active_only=True)


@router.get("/payment-info", response_model=PaymentInfo)
async def payment_info(_: CurrentPrincipal, service: ServiceDep) -> PaymentInfo:
    return await service.payment_info()


@router.post(
    "/requests",
    response_model=PlanRequestView,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("RATE_LIMIT_UPLOAD"))],
)
async def create_request(
    principal: CurrentPrincipal,
    service: ServiceDep,
    plan_key: Annotated[str, Form(max_length=40)],
    payment_method: Annotated[str, Form(max_length=80)],
    transaction_ref: Annotated[str, Form(min_length=3, max_length=120)],
    proof: Annotated[UploadFile, File()],
    note: Annotated[str | None, Form(max_length=1000)] = None,
) -> PlanRequestView:
    data = await proof.read()
    return await service.create_request(
        principal.user_id,
        plan_key,
        payment_method,
        transaction_ref,
        note,
        proof.filename or "proof",
        data,
    )


@router.get("/requests", response_model=list[PlanRequestView])
async def my_requests(
    principal: CurrentPrincipal, service: ServiceDep, settings: SettingsDep
) -> list[PlanRequestView]:
    return await service.my_requests(principal.user_id, settings.PAGINATION_DEFAULT_PAGE_SIZE)


@router.post("/requests/{request_id}/cancel", response_model=PlanRequestView)
async def cancel_request(
    request_id: str, principal: CurrentPrincipal, service: ServiceDep
) -> PlanRequestView:
    return await service.cancel_request(principal.user_id, request_id)


@router.get("/requests/{request_id}/proof")
async def my_proof(request_id: str, principal: CurrentPrincipal, service: ServiceDep) -> Response:
    data, mime, _ = await service.proof(request_id, principal.user_id)
    return Response(data, media_type=mime, headers={"Cache-Control": "private, no-store"})
