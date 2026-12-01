from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.auth import require_permissions
from app.core.config import Settings
from app.core.container import Container, provide
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest, PermissionSpec, ScheduledJob
from app.modules.embeddings.providers import embedding_providers
from app.modules.embeddings.public import SimilarityPort
from app.modules.embeddings.repository import EmbeddingsRepository, ensure_indexes
from app.modules.embeddings.service import EmbeddingService

EMBEDDINGS_MANAGE = "embeddings:manage"

admin_router = APIRouter(
    prefix="/embeddings",
    tags=["admin: embeddings"],
    dependencies=[Depends(require_permissions(EMBEDDINGS_MANAGE))],
)
ServiceDep = Annotated[EmbeddingService, Depends(provide(EmbeddingService))]


@admin_router.get("/status")
async def embedding_status(service: ServiceDep) -> dict[str, object]:
    return await service.status()


@admin_router.post("/reset")
async def reset_embeddings(service: ServiceDep) -> dict[str, object]:
    await service.reset()
    return await service.status()


def register(container: Container) -> None:
    def build(c: Container) -> EmbeddingService:
        s = c.resolve(Settings)
        return EmbeddingService(
            provider=embedding_providers.get(s.EMBEDDING_PROVIDER)(s),
            repository=EmbeddingsRepository(c.resolve(MongoConnection).db),
            max_chars=s.EMBEDDING_TEXT_MAX_CHARS,
            max_per_run=s.EMBEDDING_MAX_PER_RUN,
            slow_ms_per_text=s.EMBEDDING_SLOW_MS_PER_TEXT,
        )

    container.register(EmbeddingService, build)
    container.register(SimilarityPort, lambda c: c.resolve(EmbeddingService))  # type: ignore[type-abstract]


async def process_queue(container: Container) -> None:
    await container.resolve(EmbeddingService).process_queue()


manifest = ModuleManifest(
    name="embeddings",
    admin_routers=[admin_router],
    permissions=[PermissionSpec(EMBEDDINGS_MANAGE, "View and reset semantic-matching status")],
    register=register,
    ensure_indexes=ensure_indexes,
    scheduled_jobs=[
        ScheduledJob("embeddings.process_queue", "EMBEDDING_QUEUE_INTERVAL_MINUTES", process_queue)
    ],
)
