from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import require_permissions
from app.core.container import provide
from app.modules.jobs.models import HealthResult
from app.modules.jobs.permissions import JOB_SOURCES_MANAGE
from app.modules.jobs.sources_service import SourcesService, SourceView

admin_router = APIRouter(
    prefix="/job-sources",
    tags=["admin: job sources"],
    dependencies=[Depends(require_permissions(JOB_SOURCES_MANAGE))],
)

SourcesDep = Annotated[SourcesService, Depends(provide(SourcesService))]


class SourceUpdate(BaseModel):
    enabled: bool | None = None
    values: dict[str, Any] = {}


@admin_router.get("", response_model=list[SourceView])
async def list_sources(sources: SourcesDep) -> list[SourceView]:
    return await sources.list_admin()


@admin_router.put("/{key}", response_model=SourceView)
async def update_source(key: str, body: SourceUpdate, sources: SourcesDep) -> SourceView:
    return await sources.update_admin(key, body.enabled, body.values)


@admin_router.post("/{key}/test", response_model=HealthResult)
async def test_source(key: str, sources: SourcesDep) -> HealthResult:
    return await sources.test(key, None)
