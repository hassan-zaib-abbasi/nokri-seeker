from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel, Field

from app.core.auth import CurrentPrincipal
from app.core.config import Settings
from app.core.container import provide
from app.core.entitlements import require_feature
from app.core.errors import ValidationAppError
from app.core.rate_limit import rate_limit
from app.modules.jobs.models import HealthResult, JobQuery, WorkMode
from app.modules.jobs.public import FetchResult, JobUserState, JobView
from app.modules.jobs.service import JobsService
from app.modules.jobs.sources_service import SourcesService, UserSourceView

router = APIRouter(tags=["jobs"])
CONNECTIONS = [Depends(require_feature("connections"))]

JobsDep = Annotated[JobsService, Depends(provide(JobsService))]
SourcesDep = Annotated[SourcesService, Depends(provide(SourcesService))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]


class StateRequest(BaseModel):
    saved: bool | None = None
    hidden: bool | None = None
    viewed: bool = False


class ImportTextRequest(BaseModel):
    text: str = Field(min_length=40, max_length=60000)
    url: str | None = Field(default=None, max_length=2000)


class ConnectionUpdate(BaseModel):
    enabled: bool | None = None
    values: dict[str, Any] = {}


@router.post(
    "/jobs/fetch",
    response_model=FetchResult,
    dependencies=[Depends(rate_limit("RATE_LIMIT_JOB_SEARCH"))],
)
async def fetch_jobs(body: JobQuery, principal: CurrentPrincipal, jobs: JobsDep) -> FetchResult:
    return await jobs.fetch(principal.user_id, body)


@router.get("/jobs/{job_id}", response_model=JobView)
async def get_job(job_id: str, principal: CurrentPrincipal, jobs: JobsDep) -> JobView:
    return await jobs.get(principal.user_id, job_id)


@router.put("/jobs/{job_id}/state", response_model=JobUserState)
async def set_job_state(
    job_id: str, body: StateRequest, principal: CurrentPrincipal, jobs: JobsDep
) -> JobUserState:
    return await jobs.set_state(principal.user_id, job_id, body.saved, body.hidden, body.viewed)


@router.post(
    "/jobs/import/text",
    response_model=JobView,
    status_code=201,
    dependencies=[Depends(rate_limit("RATE_LIMIT_AI_EXTRACT"))],
)
async def import_job_text(
    body: ImportTextRequest, principal: CurrentPrincipal, jobs: JobsDep
) -> JobView:
    return await jobs.import_text(principal.user_id, body.text, body.url)


@router.post("/jobs/import/file", status_code=201)
async def import_job_file(
    principal: CurrentPrincipal,
    jobs: JobsDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
) -> dict[str, Any]:
    max_bytes = int(settings.UPLOAD_MAX_SIZE_MB * 1024 * 1024)
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValidationAppError("The file is too large", code="file_too_large")
    return await jobs.import_file(principal.user_id, file.filename or "", data)


@router.get("/jobs", response_model=list[JobView])
async def browse_jobs(
    principal: CurrentPrincipal,
    jobs: JobsDep,
    settings: SettingsDep,
    keywords: Annotated[str, Query(max_length=200)] = "",
    location: Annotated[str | None, Query(max_length=120)] = None,
    work_modes: Annotated[list[WorkMode] | None, Query()] = None,
    days: Annotated[int | None, Query(ge=1)] = None,
    saved: Annotated[bool, Query()] = False,
    limit: Annotated[int | None, Query(ge=1)] = None,
) -> list[JobView]:
    query = JobQuery(
        keywords=keywords,
        location=location,
        work_modes=work_modes or [],
        days=days or settings.JOB_SEARCH_DEFAULT_DAYS,
    )
    size = min(limit or settings.PAGINATION_MAX_PAGE_SIZE, settings.PAGINATION_MAX_PAGE_SIZE)
    return await jobs.browse(principal.user_id, query, size, saved_only=saved)


@router.get("/connections", response_model=list[UserSourceView], dependencies=CONNECTIONS)
async def list_connections(
    principal: CurrentPrincipal, sources: SourcesDep
) -> list[UserSourceView]:
    return await sources.list_for_user(principal.user_id)


@router.put("/connections/{key}", response_model=UserSourceView, dependencies=CONNECTIONS)
async def update_connection(
    key: str, body: ConnectionUpdate, principal: CurrentPrincipal, sources: SourcesDep
) -> UserSourceView:
    return await sources.update_user(principal.user_id, key, body.enabled, body.values)


@router.post("/connections/{key}/test", response_model=HealthResult, dependencies=CONNECTIONS)
async def test_connection(
    key: str, principal: CurrentPrincipal, sources: SourcesDep
) -> HealthResult:
    return await sources.test(key, principal.user_id)
