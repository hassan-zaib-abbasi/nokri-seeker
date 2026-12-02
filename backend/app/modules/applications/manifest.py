from app.core.container import Container
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest
from app.modules.applications.public import ApplicationsPort
from app.modules.applications.repository import ApplicationsRepository, ensure_indexes
from app.modules.applications.router import router
from app.modules.applications.service import ApplicationsService
from app.modules.audit.public import AuditPort
from app.modules.documents.public import TemplatesPort
from app.modules.jobs.public import JobsPort
from app.modules.matching.public import MatchingPort
from app.modules.system_settings.public import SystemSettingsPort


def register(container: Container) -> None:
    container.register(
        ApplicationsService,
        lambda c: ApplicationsService(
            repository=ApplicationsRepository(c.resolve(MongoConnection).db),
            jobs=c.resolve(JobsPort),  # type: ignore[type-abstract]
            matching=c.resolve(MatchingPort),  # type: ignore[type-abstract]
            settings=c.resolve(SystemSettingsPort),  # type: ignore[type-abstract]
            templates=c.resolve(TemplatesPort),  # type: ignore[type-abstract]
            audit=c.resolve(AuditPort),  # type: ignore[type-abstract]
        ),
    )
    container.register(ApplicationsPort, lambda c: c.resolve(ApplicationsService))  # type: ignore[type-abstract]


manifest = ModuleManifest(
    name="applications",
    depends_on=["audit", "jobs", "matching", "system_settings", "documents", "users"],
    routers=[router],
    register=register,
    ensure_indexes=ensure_indexes,
)
