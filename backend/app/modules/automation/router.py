from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.auth import CurrentPrincipal
from app.core.container import provide
from app.core.entitlements import require_feature
from app.core.pagination import Page, PageParamsDep
from app.modules.automation.public import RuleView, RunView, SettingsView
from app.modules.automation.service import (
    AutomationService,
    Decisions,
    RuleInput,
    SettingsInput,
    StartRun,
)

router = APIRouter(
    prefix="/automation",
    tags=["automation"],
    dependencies=[Depends(require_feature("automation"))],
)
ServiceDep = Annotated[AutomationService, Depends(provide(AutomationService))]


@router.get("/settings", response_model=SettingsView)
async def get_settings(principal: CurrentPrincipal, service: ServiceDep) -> SettingsView:
    return await service.settings_for(principal.user_id)


@router.put("/settings", response_model=SettingsView)
async def put_settings(
    body: SettingsInput, principal: CurrentPrincipal, service: ServiceDep
) -> SettingsView:
    return await service.update_settings(principal.user_id, body)


@router.get("/rules", response_model=list[RuleView])
async def list_rules(principal: CurrentPrincipal, service: ServiceDep) -> list[RuleView]:
    return await service.rules(principal.user_id)


@router.post("/rules", response_model=RuleView, status_code=status.HTTP_201_CREATED)
async def create_rule(
    body: RuleInput, principal: CurrentPrincipal, service: ServiceDep
) -> RuleView:
    return await service.create_rule(principal.user_id, body)


@router.put("/rules/{rule_id}", response_model=RuleView)
async def update_rule(
    rule_id: str, body: RuleInput, principal: CurrentPrincipal, service: ServiceDep
) -> RuleView:
    return await service.update_rule(principal.user_id, rule_id, body)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rule(rule_id: str, principal: CurrentPrincipal, service: ServiceDep) -> Response:
    await service.delete_rule(principal.user_id, rule_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/runs", response_model=Page[RunView])
async def list_runs(
    principal: CurrentPrincipal, service: ServiceDep, params: PageParamsDep
) -> Page[RunView]:
    return await service.runs(principal.user_id, params)


@router.post("/runs", response_model=RunView, status_code=status.HTTP_202_ACCEPTED)
async def start_run(body: StartRun, principal: CurrentPrincipal, service: ServiceDep) -> RunView:
    return await service.start(principal.user_id, body)


@router.get("/runs/{run_id}", response_model=RunView)
async def get_run(run_id: str, principal: CurrentPrincipal, service: ServiceDep) -> RunView:
    return await service.run(principal.user_id, run_id)


@router.post("/runs/{run_id}/decisions", response_model=RunView)
async def decide(
    run_id: str, body: Decisions, principal: CurrentPrincipal, service: ServiceDep
) -> RunView:
    return await service.decide(principal.user_id, run_id, body)


@router.post("/runs/{run_id}/cancel", response_model=RunView)
async def cancel_run(run_id: str, principal: CurrentPrincipal, service: ServiceDep) -> RunView:
    return await service.cancel(principal.user_id, run_id)
