from datetime import timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import CurrentPrincipal
from app.core.clock import utcnow
from app.core.config import Settings
from app.core.container import Container, provide
from app.core.modules import ModuleManifest
from app.modules.ai_usage.public import AIUsagePort, QuotaStatus
from app.modules.applications.public import ApplicationsPort, ReminderStatus, ReminderView
from app.modules.candidate.public import CandidatePort
from app.modules.documents.public import DocumentsPort
from app.modules.jobs.public import JobsPort
from app.modules.matching.public import MatchingPort
from app.modules.system_settings.public import SystemSettingsPort

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class DashboardService:
    def __init__(self, container: Container) -> None:
        self._c = container

    def _port(self, key: type) -> Any:
        return self._c.resolve(key)

    async def summary(self, user_id: str) -> dict[str, Any]:
        settings = self._c.resolve(Settings)
        system: SystemSettingsPort = self._port(SystemSettingsPort)
        applications: ApplicationsPort = self._port(ApplicationsPort)
        matching: MatchingPort = self._port(MatchingPort)
        candidate: CandidatePort = self._port(CandidatePort)
        documents: DocumentsPort = self._port(DocumentsPort)
        usage: AIUsagePort = self._port(AIUsagePort)
        threshold = int(await system.get("alerts.default_min_score"))
        week_ago = utcnow() - timedelta(days=settings.DASHBOARD_NEW_MATCHES_DAYS)
        upcoming: list[ReminderView] = [
            r for r in await applications.reminders(user_id, ReminderStatus.PENDING, None)
        ][: settings.DASHBOARD_LIST_LIMIT]
        matches = await matching.recent_matches(
            user_id, week_ago, threshold, settings.DASHBOARD_LIST_LIMIT
        )
        jobs: JobsPort = self._port(JobsPort)
        by_id = {j.id: j for j in await jobs.get_many(user_id, [m["job_id"] for m in matches])}
        top = [
            {
                "job_id": m["job_id"],
                "score": m["score"],
                "title": by_id[m["job_id"]].title,
                "company": by_id[m["job_id"]].company,
                "location": by_id[m["job_id"]].location,
                "missing_skills": m.get("missing_skills", []),
            }
            for m in matches
            if m["job_id"] in by_id
        ]
        return {
            "applications_by_status": await applications.counts_by_status(user_id),
            "recent_activity": await applications.recent_activity(
                user_id, settings.DASHBOARD_LIST_LIMIT
            ),
            "upcoming_reminders": [r.model_dump(mode="json") for r in upcoming],
            "new_matches": await matching.count_new(user_id, week_ago, threshold),
            "top_matches": top,
            "match_threshold": threshold,
            "profile_completeness": await candidate.completeness(user_id),
            "skill_gaps": await matching.skill_gaps(
                user_id, threshold, settings.DASHBOARD_LIST_LIMIT
            ),
            "documents": await documents.count_for_user(user_id),
            "ai_usage": (await usage.status_for(user_id)).model_dump(),
        }


class DashboardResponse(BaseModel):
    applications_by_status: dict[str, int]
    recent_activity: list[dict[str, Any]]
    upcoming_reminders: list[dict[str, Any]]
    new_matches: int
    top_matches: list[dict[str, Any]]
    match_threshold: int
    profile_completeness: int
    skill_gaps: list[dict[str, Any]]
    documents: int
    ai_usage: QuotaStatus


ServiceDep = Annotated[DashboardService, Depends(provide(DashboardService))]


@router.get("", response_model=DashboardResponse)
async def dashboard(principal: CurrentPrincipal, service: ServiceDep) -> DashboardResponse:
    return DashboardResponse.model_validate(await service.summary(principal.user_id))


def register(container: Container) -> None:
    container.register(DashboardService, lambda c: DashboardService(c))


manifest = ModuleManifest(
    name="dashboard",
    depends_on=[
        "applications",
        "jobs",
        "matching",
        "candidate",
        "documents",
        "ai_usage",
        "system_settings",
    ],
    routers=[router],
    register=register,
)
