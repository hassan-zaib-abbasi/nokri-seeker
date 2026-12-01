from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel

from app.core.auth import CurrentPrincipal, Principal, require_permissions
from app.core.config import Settings
from app.core.container import provide
from app.modules.audit.public import AuditPort, AuditRecord
from app.modules.billing.models import (
    Decision,
    Feature,
    NewPlan,
    PlanInput,
    PlanRequestView,
    PlanView,
    RequestStatus,
    SubscriptionUpdate,
    SubscriptionView,
)
from app.modules.billing.permissions import BILLING_MANAGE
from app.modules.billing.service import BillingService

admin_router = APIRouter(
    prefix="/billing",
    tags=["admin: billing"],
    dependencies=[Depends(require_permissions(BILLING_MANAGE))],
)
ServiceDep = Annotated[BillingService, Depends(provide(BillingService))]
AuditDep = Annotated[AuditPort, Depends(provide(AuditPort))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]


class PendingCount(BaseModel):
    pending: int


async def _audit(
    audit: AuditPort,
    principal: Principal,
    request: Request,
    action: str,
    target_type: str,
    target_id: str,
    changes: dict[str, Any] | None = None,
) -> None:
    await audit.record(
        AuditRecord(
            actor_id=principal.user_id,
            actor_email=principal.email,
            action=action,
            target_type=target_type,
            target_id=target_id,
            changes=changes or {},
            ip=request.client.host if request.client else None,
        )
    )


@admin_router.get("/features", response_model=list[Feature])
async def features(service: ServiceDep) -> list[Feature]:
    return service.features()


@admin_router.get("/plans", response_model=list[PlanView])
async def plans(service: ServiceDep) -> list[PlanView]:
    return await service.plans(active_only=False)


@admin_router.post("/plans", response_model=PlanView, status_code=201)
async def create_plan(
    body: NewPlan,
    request: Request,
    principal: CurrentPrincipal,
    service: ServiceDep,
    audit: AuditDep,
) -> PlanView:
    plan = await service.create_plan(body)
    await _audit(
        audit, principal, request, "billing.plan_created", "plan", body.key, body.model_dump()
    )
    return plan


@admin_router.put("/plans/{key}", response_model=PlanView)
async def update_plan(
    key: str,
    body: PlanInput,
    request: Request,
    principal: CurrentPrincipal,
    service: ServiceDep,
    audit: AuditDep,
) -> PlanView:
    plan = await service.update_plan(key, body)
    await _audit(audit, principal, request, "billing.plan_updated", "plan", key, body.model_dump())
    return plan


@admin_router.get("/requests", response_model=list[PlanRequestView])
async def requests(
    service: ServiceDep,
    settings: SettingsDep,
    status: Annotated[RequestStatus | None, Query()] = None,
) -> list[PlanRequestView]:
    return await service.list_requests(status, settings.PAGINATION_MAX_PAGE_SIZE)


@admin_router.get("/requests/pending-count", response_model=PendingCount)
async def pending_count(service: ServiceDep) -> PendingCount:
    return PendingCount(pending=await service.pending_count())


@admin_router.get("/requests/{request_id}/proof")
async def proof(request_id: str, service: ServiceDep) -> Response:
    data, mime, _ = await service.proof(request_id, None)
    return Response(data, media_type=mime, headers={"Cache-Control": "private, no-store"})


@admin_router.post("/requests/{request_id}/approve", response_model=PlanRequestView)
async def approve(
    request_id: str,
    body: Decision,
    request: Request,
    principal: CurrentPrincipal,
    service: ServiceDep,
    audit: AuditDep,
) -> PlanRequestView:
    result = await service.approve(request_id, body, principal.email)
    await _audit(
        audit,
        principal,
        request,
        "billing.request_approved",
        "user",
        result.user_id,
        {"plan": result.plan_key, "request": request_id},
    )
    return result


@admin_router.post("/requests/{request_id}/reject", response_model=PlanRequestView)
async def reject(
    request_id: str,
    body: Decision,
    request: Request,
    principal: CurrentPrincipal,
    service: ServiceDep,
    audit: AuditDep,
) -> PlanRequestView:
    result = await service.reject(request_id, body, principal.email)
    await _audit(
        audit,
        principal,
        request,
        "billing.request_rejected",
        "user",
        result.user_id,
        {"plan": result.plan_key, "request": request_id, "reason": body.note},
    )
    return result


@admin_router.get("/users/{user_id}", response_model=SubscriptionView)
async def user_subscription(user_id: str, service: ServiceDep) -> SubscriptionView:
    return await service.subscription(user_id)


@admin_router.put("/users/{user_id}", response_model=SubscriptionView)
async def set_user_subscription(
    user_id: str,
    body: SubscriptionUpdate,
    request: Request,
    principal: CurrentPrincipal,
    service: ServiceDep,
    audit: AuditDep,
) -> SubscriptionView:
    result = await service.set_subscription(user_id, body, principal.email)
    await _audit(
        audit,
        principal,
        request,
        "billing.subscription_set",
        "user",
        user_id,
        body.model_dump(mode="json"),
    )
    return result
