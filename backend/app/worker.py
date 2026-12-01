"""Background worker: runs every module's scheduled jobs. Start with `python -m app.worker`."""

import asyncio
import signal

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app import bootstrap
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.modules import JobCatalog
from app.modules.scheduler.service import JobRunner

logger = get_logger("worker")


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT, settings.LOG_REDACT_KEYS)
    container, manifests = bootstrap.build(settings)
    await bootstrap.start(container, manifests)
    runner = container.resolve(JobRunner)
    scheduler = AsyncIOScheduler(timezone=settings.APP_TIMEZONE)

    if settings.SCHEDULER_ENABLED:
        for job in container.resolve(JobCatalog).jobs:
            minutes = int(getattr(settings, job.interval_setting))
            scheduler.add_job(
                runner.run,
                "interval",
                minutes=minutes,
                args=[job, "schedule"],
                id=job.name,
                max_instances=1,
                coalesce=True,
            )
            scheduler.add_job(runner.run, args=[job, "startup"], id=f"{job.name}:startup")
            logger.info("job_scheduled", job=job.name, every_minutes=minutes)
        scheduler.start()
    else:
        logger.warning("scheduler_disabled")

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            signal.signal(sig, lambda *_: stop.set())
    await stop.wait()
    scheduler.shutdown(wait=False)
    await bootstrap.stop(container, manifests)


if __name__ == "__main__":
    asyncio.run(main())
