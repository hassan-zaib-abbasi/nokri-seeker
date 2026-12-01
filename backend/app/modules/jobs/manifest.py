from collections.abc import Callable

import httpx

from app.core.config import Settings
from app.core.container import Container
from app.core.crypto import SecretBox
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest, PermissionSpec, ScheduledJob
from app.modules.ai.public import AIPort
from app.modules.candidate.public import SkillsPort
from app.modules.embeddings.public import SimilarityPort
from app.modules.jobs import sources as _sources  # noqa: F401  (registers adapters)
from app.modules.jobs.admin_router import admin_router
from app.modules.jobs.permissions import JOB_SOURCES_MANAGE
from app.modules.jobs.public import JobsPort
from app.modules.jobs.repository import PostingsRepository, SourcesRepository, ensure_indexes
from app.modules.jobs.router import router
from app.modules.jobs.service import JobsService
from app.modules.jobs.sources_service import SourcesService


def http_factory(settings: Settings) -> Callable[[], httpx.AsyncClient]:
    def build() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=settings.JOB_SOURCE_TIMEOUT_SECONDS,
            headers={"User-Agent": settings.HTTP_USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )

    return build


def register(container: Container) -> None:
    def build_sources(c: Container) -> SourcesService:
        s = c.resolve(Settings)
        return SourcesService(
            repository=SourcesRepository(c.resolve(MongoConnection).db),
            secrets=c.resolve(SecretBox),
            seed_dir=s.SEED_DIR,
            http_factory=http_factory(s),
            max_results=s.JOB_SEARCH_MAX_RESULTS_PER_SOURCE,
            description_max_chars=s.JOB_DESCRIPTION_MAX_CHARS,
        )

    def build_jobs(c: Container) -> JobsService:
        s = c.resolve(Settings)
        return JobsService(
            postings=PostingsRepository(c.resolve(MongoConnection).db),
            sources=c.resolve(SourcesService),
            skills=c.resolve(SkillsPort),  # type: ignore[type-abstract]
            similarity=c.resolve(SimilarityPort),  # type: ignore[type-abstract]
            ai=c.resolve(AIPort),  # type: ignore[type-abstract]
            http_factory=http_factory(s),
            timeout_seconds=s.JOB_SOURCE_TIMEOUT_SECONDS,
            cache_minutes=s.JOB_SOURCE_CACHE_MINUTES,
            dedup_threshold=s.JOB_DEDUP_TITLE_THRESHOLD,
            dedup_window_days=s.JOB_DEDUP_WINDOW_DAYS,
            max_days=s.JOB_SEARCH_MAX_DAYS,
            import_max_rows=s.JOB_IMPORT_MAX_ROWS,
            description_max_chars=s.JOB_DESCRIPTION_MAX_CHARS,
        )

    container.register(SourcesService, build_sources)
    container.register(JobsService, build_jobs)
    container.register(JobsPort, lambda c: c.resolve(JobsService))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await ensure_indexes(
        container.resolve(MongoConnection).db, container.resolve(Settings).JOB_SOURCE_CACHE_MINUTES
    )
    await container.resolve(SourcesService).seed()


async def health_checks(container: Container) -> None:
    await container.resolve(SourcesService).check_all()


manifest = ModuleManifest(
    name="jobs",
    depends_on=["candidate", "embeddings", "ai"],
    routers=[router],
    admin_routers=[admin_router],
    permissions=[PermissionSpec(JOB_SOURCES_MANAGE, "Configure job sources and API keys")],
    register=register,
    on_startup=on_startup,
    scheduled_jobs=[
        ScheduledJob("jobs.source_health", "JOB_SOURCE_HEALTH_INTERVAL_MINUTES", health_checks)
    ],
)
