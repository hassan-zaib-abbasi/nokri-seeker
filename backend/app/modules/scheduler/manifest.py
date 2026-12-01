from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.modules import JobCatalog, ModuleManifest
from app.modules.scheduler.admin_router import admin_router
from app.modules.scheduler.permissions import PERMISSIONS
from app.modules.scheduler.public import JobsPort
from app.modules.scheduler.repository import SchedulerRepository, ensure_indexes
from app.modules.scheduler.service import JobRunner


def register(container: Container) -> None:
    container.register(
        JobRunner,
        lambda c: JobRunner(
            SchedulerRepository(c.resolve(MongoConnection).db),
            c.resolve(JobCatalog),
            c,
            c.resolve(Settings).SCHEDULER_LOCK_TTL_SECONDS,
        ),
    )
    container.register(JobsPort, lambda c: c.resolve(JobRunner))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await ensure_indexes(
        container.resolve(MongoConnection).db, container.resolve(Settings).JOB_RUNS_RETENTION_DAYS
    )


manifest = ModuleManifest(
    name="scheduler",
    required=True,
    admin_routers=[admin_router],
    permissions=PERMISSIONS,
    register=register,
    on_startup=on_startup,
)
