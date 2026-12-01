from datetime import datetime
from typing import Any

from app.core.clock import utcnow
from app.core.container import Container
from app.core.errors import NotFoundError
from app.core.logging import get_logger
from app.core.modules import JobCatalog, ScheduledJob
from app.core.pagination import Page, PageParams
from app.modules.scheduler.repository import SchedulerRepository

logger = get_logger(__name__)


class JobRunner:
    def __init__(
        self,
        repository: SchedulerRepository,
        catalog: JobCatalog,
        container: Container,
        lock_ttl: int,
    ) -> None:
        self._repository = repository
        self._catalog = catalog
        self._container = container
        self._lock_ttl = lock_ttl

    async def run(self, job: ScheduledJob, trigger: str) -> bool:
        if not await self._repository.acquire(job.name, self._lock_ttl):
            logger.info("job_skipped_locked", job=job.name)
            return False
        started = utcnow()
        run_id = await self._repository.start_run(job.name, trigger)
        error: str | None = None
        try:
            await job.handler(self._container)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            logger.exception("job_failed", job=job.name)
        finally:
            await self._repository.finish_run(run_id, started, error)
            await self._repository.release(job.name)
        return error is None

    async def run_now(self, name: str) -> bool:
        job = self._catalog.get(name)
        if job is None:
            raise NotFoundError("Unknown job")
        return await self.run(job, "manual")

    async def jobs(self) -> list[dict[str, Any]]:
        result = []
        for job in self._catalog.jobs:
            last = await self._repository.last_run(job.name)
            result.append(
                {
                    "name": job.name,
                    "interval_setting": job.interval_setting,
                    "last_status": last["status"] if last else None,
                    "last_started_at": last["started_at"] if last else None,
                    "last_error": last["error"] if last else None,
                }
            )
        return result

    async def runs(
        self, name: str | None, status: str | None, params: PageParams
    ) -> Page[dict[str, Any]]:
        docs, total = await self._repository.recent_runs(name, status, params)
        items = [{**{k: v for k, v in d.items() if k != "_id"}, "id": str(d["_id"])} for d in docs]
        return Page(items=items, total=total, page=params.page, page_size=params.page_size)

    async def failed_since(self, since: datetime) -> int:
        return await self._repository.count_failed_since(since)
