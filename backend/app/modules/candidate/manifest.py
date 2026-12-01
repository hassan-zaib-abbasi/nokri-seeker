from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.events import EventBus
from app.core.modules import ModuleManifest
from app.modules.ai.public import AIPort
from app.modules.candidate.public import CandidatePort, SkillsPort
from app.modules.candidate.repository import (
    DraftsRepository,
    SkillsRepository,
    VersionedRepository,
    ensure_indexes,
)
from app.modules.candidate.router import router
from app.modules.candidate.service import CandidateService
from app.modules.candidate.skills import SkillsService
from app.modules.documents.public import DocumentsPort
from app.modules.embeddings.public import SimilarityPort


def register(container: Container) -> None:
    def build_skills(c: Container) -> SkillsService:
        return SkillsService(
            SkillsRepository(c.resolve(MongoConnection).db), c.resolve(Settings).SEED_DIR
        )

    def build_service(c: Container) -> CandidateService:
        s = c.resolve(Settings)
        db = c.resolve(MongoConnection).db
        return CandidateService(
            profiles=VersionedRepository(db, "candidate_profiles"),
            preferences=VersionedRepository(db, "candidate_preferences"),
            drafts=DraftsRepository(db),
            skills=c.resolve(SkillsService),
            documents=c.resolve(DocumentsPort),  # type: ignore[type-abstract]
            ai=c.resolve(AIPort),  # type: ignore[type-abstract]
            similarity=c.resolve(SimilarityPort),  # type: ignore[type-abstract]
            events=c.resolve(EventBus),
            seed_dir=s.SEED_DIR,
            completeness_file=s.PROFILE_COMPLETENESS_FILE,
            profile_text_max_chars=s.PROFILE_TEXT_MAX_CHARS,
        )

    container.register(SkillsService, build_skills)
    container.register(SkillsPort, lambda c: c.resolve(SkillsService))  # type: ignore[type-abstract]
    container.register(CandidateService, build_service)
    container.register(CandidatePort, lambda c: c.resolve(CandidateService))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await container.resolve(SkillsService).load()


manifest = ModuleManifest(
    name="candidate",
    depends_on=["documents", "ai", "embeddings"],
    routers=[router],
    register=register,
    on_startup=on_startup,
    ensure_indexes=ensure_indexes,
)
