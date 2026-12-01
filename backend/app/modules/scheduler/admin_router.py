from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.core.auth import require_permissions
from app.core.container import provide
from app.core.pagination import Page, PageParamsDep
from app.modules.scheduler.permissions import JOBS_MANAGE
from app.modules.scheduler.service import JobRunner

admin_router = APIRouter(
    prefix="/jobs", tags=["admin: jobs"], dependencies=[Depends(require_permissions(JOBS_MANAGE))]
)

RunnerDep = Annotated[JobRunner, Depends(provide(JobRunner))]


@admin_router.get("")
async def list_jobs(runner: RunnerDep) -> list[dict[str, Any]]:
    return await runner.jobs()


@admin_router.get("/runs")
async def list_runs(
    runner: RunnerDep,
    params: PageParamsDep,
    name: Annotated[str | None, Query()] = None,
    run_status: Annotated[str | None, Query(alias="status")] = None,
) -> Page[dict[str, Any]]:
    return await runner.runs(name, run_status, params)


@admin_router.post("/{name}/run")
async def run_job(name: str, runner: RunnerDep) -> dict[str, bool]:
    return {"succeeded": await runner.run_now(name)}
