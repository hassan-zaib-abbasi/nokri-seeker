from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.core.auth import CurrentPrincipal
from app.core.config import Settings
from app.core.container import provide
from app.core.rate_limit import rate_limit
from app.modules.jobs.public import JobQuery, WorkMode
from app.modules.matching.analysis_schema import JobAnalysis
from app.modules.matching.service import (
    AnalysisResponse,
    MatchedJob,
    MatchingService,
    SearchResponse,
)

router = APIRouter(tags=["matching"])

MatchingDep = Annotated[MatchingService, Depends(provide(MatchingService))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]


class SearchRequest(JobQuery):
    min_score: int = Field(default=0, ge=0, le=100)
    sort: Literal["score", "date"] = "score"
    fetch: bool = True


class JobDetailResponse(BaseModel):
    item: MatchedJob
    analysis: JobAnalysis | None


@router.post(
    "/search",
    response_model=SearchResponse,
    dependencies=[Depends(rate_limit("RATE_LIMIT_JOB_SEARCH"))],
)
async def search(
    body: SearchRequest, principal: CurrentPrincipal, matching: MatchingDep
) -> SearchResponse:
    query = JobQuery(**body.model_dump(include=set(JobQuery.model_fields)))
    return await matching.search(principal.user_id, query, body.min_score, body.sort, body.fetch)


@router.get("/matches/saved", response_model=list[MatchedJob])
async def saved_matches(
    principal: CurrentPrincipal,
    matching: MatchingDep,
    settings: SettingsDep,
    keywords: Annotated[str, Query(max_length=200)] = "",
    work_modes: Annotated[list[WorkMode] | None, Query()] = None,
) -> list[MatchedJob]:
    query = JobQuery(
        keywords=keywords, work_modes=work_modes or [], days=settings.JOB_SEARCH_MAX_DAYS
    )
    return await matching.saved(principal.user_id, query)


@router.get("/matches/{job_id}", response_model=JobDetailResponse)
async def job_detail(
    job_id: str, principal: CurrentPrincipal, matching: MatchingDep
) -> JobDetailResponse:
    item, analysis = await matching.job_detail(principal.user_id, job_id)
    return JobDetailResponse(item=item, analysis=analysis)


@router.post(
    "/matches/{job_id}/analysis",
    response_model=AnalysisResponse,
    dependencies=[Depends(rate_limit("RATE_LIMIT_AI"))],
)
async def analyze_job(
    job_id: str, principal: CurrentPrincipal, matching: MatchingDep
) -> AnalysisResponse:
    return await matching.analyze(principal.user_id, job_id)
