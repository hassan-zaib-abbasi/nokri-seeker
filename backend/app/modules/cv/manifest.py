from app.core.container import Container
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest
from app.modules.ai.public import AIPort
from app.modules.applications.public import ApplicationsPort
from app.modules.candidate.public import CandidatePort, SkillsPort
from app.modules.cv.router import router
from app.modules.cv.service import CVService
from app.modules.documents.public import DocumentsPort, TemplatesPort
from app.modules.jobs.public import JobsPort
from app.modules.matching.public import MatchingPort
from app.modules.system_settings.public import SystemSettingsPort


def register(container: Container) -> None:
    container.register(
        CVService,
        lambda c: CVService(
            db=c.resolve(MongoConnection).db,
            candidate=c.resolve(CandidatePort),  # type: ignore[type-abstract]
            skills=c.resolve(SkillsPort),  # type: ignore[type-abstract]
            documents=c.resolve(DocumentsPort),  # type: ignore[type-abstract]
            templates=c.resolve(TemplatesPort),  # type: ignore[type-abstract]
            jobs=c.resolve(JobsPort),  # type: ignore[type-abstract]
            matching=c.resolve(MatchingPort),  # type: ignore[type-abstract]
            applications=c.resolve(ApplicationsPort),  # type: ignore[type-abstract]
            ai=c.resolve(AIPort),  # type: ignore[type-abstract]
            settings=c.resolve(SystemSettingsPort),  # type: ignore[type-abstract]
        ),
    )


async def on_startup(container: Container) -> None:
    await container.resolve(CVService).ensure_indexes()


manifest = ModuleManifest(
    name="cv",
    depends_on=[
        "candidate",
        "documents",
        "jobs",
        "matching",
        "applications",
        "ai",
        "system_settings",
    ],
    routers=[router],
    register=register,
    on_startup=on_startup,
)
