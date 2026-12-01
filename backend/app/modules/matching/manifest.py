from app.core.container import Container
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest
from app.modules.ai.public import AIPort
from app.modules.candidate.public import CandidatePort
from app.modules.embeddings.public import SimilarityPort
from app.modules.jobs.public import JobsPort
from app.modules.matching.public import MatchingPort
from app.modules.matching.router import router
from app.modules.matching.service import MatchingService
from app.modules.system_settings.public import FxPort, SystemSettingsPort


def register(container: Container) -> None:
    container.register(
        MatchingService,
        lambda c: MatchingService(
            db=c.resolve(MongoConnection).db,
            jobs=c.resolve(JobsPort),  # type: ignore[type-abstract]
            candidate=c.resolve(CandidatePort),  # type: ignore[type-abstract]
            similarity=c.resolve(SimilarityPort),  # type: ignore[type-abstract]
            ai=c.resolve(AIPort),  # type: ignore[type-abstract]
            settings=c.resolve(SystemSettingsPort),  # type: ignore[type-abstract]
            fx=c.resolve(FxPort),  # type: ignore[type-abstract]
        ),
    )
    container.register(MatchingPort, lambda c: c.resolve(MatchingService))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await container.resolve(MatchingService).ensure_indexes()


manifest = ModuleManifest(
    name="matching",
    depends_on=["jobs", "candidate", "embeddings", "ai", "system_settings"],
    routers=[router],
    register=register,
    on_startup=on_startup,
)
