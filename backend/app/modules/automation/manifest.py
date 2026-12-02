from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest, ScheduledJob
from app.modules.applications.public import ApplicationsPort
from app.modules.audit.public import AuditPort
from app.modules.automation.public import AutomationPort
from app.modules.automation.repository import (
    AppliedRepository,
    RulesRepository,
    RunsRepository,
    SettingsRepository,
    ensure_indexes,
)
from app.modules.automation.router import router
from app.modules.automation.runner import PlaywrightRunnerProvider, RunnerProvider
from app.modules.automation.service import AutomationService, process_queue_job, retention_job
from app.modules.documents.public import DocumentsPort
from app.modules.users.public import UsersPort


def register(container: Container) -> None:
    container.register(RunsRepository, lambda c: RunsRepository(c.resolve(MongoConnection).db))
    container.register(
        RunnerProvider,  # type: ignore[type-abstract]
        lambda c: PlaywrightRunnerProvider(c.resolve(Settings).AUTOMATION_STEP_TIMEOUT_SECONDS),
    )
    container.register(
        AutomationService,
        lambda c: AutomationService(
            rules=RulesRepository(c.resolve(MongoConnection).db),
            runs=c.resolve(RunsRepository),
            settings_repo=SettingsRepository(c.resolve(MongoConnection).db),
            applied=AppliedRepository(c.resolve(MongoConnection).db),
            documents=c.resolve(DocumentsPort),  # type: ignore[type-abstract]
            applications=c.resolve(ApplicationsPort),  # type: ignore[type-abstract]
            users=c.resolve(UsersPort),  # type: ignore[type-abstract]
            provider=c.resolve(RunnerProvider),  # type: ignore[type-abstract]
            settings=c.resolve(Settings),
            audit=c.resolve(AuditPort),  # type: ignore[type-abstract]
        ),
    )
    container.register(AutomationPort, lambda c: c.resolve(AutomationService))  # type: ignore[type-abstract]


manifest = ModuleManifest(
    name="automation",
    depends_on=["audit", "applications", "documents", "users"],
    routers=[router],
    register=register,
    ensure_indexes=ensure_indexes,
    scheduled_jobs=[
        ScheduledJob(
            "automation.process_queue", "AUTOMATION_QUEUE_INTERVAL_MINUTES", process_queue_job
        ),
        ScheduledJob(
            "automation.retention", "AUTOMATION_RETENTION_INTERVAL_MINUTES", retention_job
        ),
    ],
)
