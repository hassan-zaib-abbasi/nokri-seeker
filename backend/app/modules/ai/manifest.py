from app.core.config import Settings
from app.core.container import Container
from app.core.crypto import SecretBox
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest
from app.modules.ai import providers as _providers  # noqa: F401  (registers provider adapters)
from app.modules.ai.admin_router import admin_router
from app.modules.ai.config_service import AIConfigService
from app.modules.ai.credentials import CredentialsService
from app.modules.ai.permissions import PERMISSIONS
from app.modules.ai.public import AIPort
from app.modules.ai.repository import (
    AICacheRepository,
    PromptsRepository,
    RoutesRepository,
    ensure_indexes,
)
from app.modules.ai.service import AIService
from app.modules.ai_usage.public import AIUsagePort

PROMPTS_SUBDIR = "prompts"


def register(container: Container) -> None:
    def build_config(c: Container) -> AIConfigService:
        s = c.resolve(Settings)
        db = c.resolve(MongoConnection).db
        return AIConfigService(
            routes=RoutesRepository(db),
            prompts=PromptsRepository(db),
            seed_dir=s.SEED_DIR,
            prompts_dir=s.TEMPLATES_DIR / PROMPTS_SUBDIR,
            tier_models={"bulk": s.AI_MODEL_BULK, "writing": s.AI_MODEL_WRITING},
            default_provider=s.AI_DEFAULT_PROVIDER,
        )

    def build_service(c: Container) -> AIService:
        return AIService(
            config=c.resolve(AIConfigService),
            usage=c.resolve(AIUsagePort),  # type: ignore[type-abstract]
            cache=AICacheRepository(c.resolve(MongoConnection).db),
            settings=c.resolve(Settings),
            credentials=c.resolve(CredentialsService),
        )

    def build_credentials(c: Container) -> CredentialsService:
        return CredentialsService(
            c.resolve(MongoConnection).db, c.resolve(SecretBox), c.resolve(Settings)
        )

    container.register(AIConfigService, build_config)
    container.register(CredentialsService, build_credentials)
    container.register(AIService, build_service)
    container.register(AIPort, lambda c: c.resolve(AIService))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await container.resolve(CredentialsService).ensure_indexes()
    await container.resolve(AIConfigService).seed()


async def on_shutdown(container: Container) -> None:
    await container.resolve(AIService).close()


manifest = ModuleManifest(
    name="ai",
    depends_on=["ai_usage", "audit"],
    admin_routers=[admin_router],
    permissions=PERMISSIONS,
    register=register,
    on_startup=on_startup,
    on_shutdown=on_shutdown,
    ensure_indexes=ensure_indexes,
)
