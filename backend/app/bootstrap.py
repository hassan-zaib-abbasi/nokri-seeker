from collections.abc import Sequence

import app.modules as modules_package
from app.core.config import Settings
from app.core.container import Container
from app.core.crypto import SecretBox
from app.core.db import MongoConnection
from app.core.events import EventBus
from app.core.modules import (
    JobCatalog,
    ModuleManifest,
    PermissionCatalog,
    discover_manifests,
    select_enabled,
)
from app.core.rate_limit import RateLimiter
from app.core.security.passwords import PasswordHasher, PasswordPolicy
from app.core.security.tokens import AccessTokenCodec
from app.core.storage import FileStorage, file_storages


def _register_core(container: Container, settings: Settings) -> None:
    container.register_instance(Settings, settings)
    container.register_instance(EventBus, EventBus())
    container.register(
        MongoConnection,
        lambda _: MongoConnection(
            settings.MONGODB_URI,
            settings.MONGODB_DB_NAME,
            settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
        ),
    )
    container.register(
        PasswordHasher,
        lambda _: PasswordHasher(
            settings.ARGON2_TIME_COST, settings.ARGON2_MEMORY_COST_KIB, settings.ARGON2_PARALLELISM
        ),
    )
    container.register(
        PasswordPolicy,
        lambda _: PasswordPolicy(
            min_length=settings.PASSWORD_MIN_LENGTH,
            require_upper=settings.PASSWORD_REQUIRE_UPPER,
            require_lower=settings.PASSWORD_REQUIRE_LOWER,
            require_digit=settings.PASSWORD_REQUIRE_DIGIT,
            require_symbol=settings.PASSWORD_REQUIRE_SYMBOL,
        ),
    )
    container.register(
        AccessTokenCodec,
        lambda _: AccessTokenCodec(
            secret=settings.JWT_SECRET_KEY.get_secret_value(),
            algorithm=settings.JWT_ALGORITHM,
            issuer=settings.JWT_ISSUER,
            audience=settings.JWT_AUDIENCE,
            ttl_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        ),
    )
    container.register(SecretBox, lambda _: SecretBox(settings.ENCRYPTION_KEYS))
    container.register(
        FileStorage,  # type: ignore[type-abstract]
        lambda _: file_storages.get(settings.STORAGE_BACKEND).from_settings(settings),
    )
    container.register(
        RateLimiter,
        lambda _: RateLimiter(settings.RATE_LIMIT_STORAGE_URI, settings.RATE_LIMIT_ENABLED),
    )


def build(settings: Settings) -> tuple[Container, list[ModuleManifest]]:
    manifests = select_enabled(discover_manifests(modules_package), settings.DISABLED_MODULES)
    container = Container()
    _register_core(container, settings)
    container.register_instance(PermissionCatalog, PermissionCatalog.from_manifests(manifests))
    container.register_instance(JobCatalog, JobCatalog.from_manifests(manifests))
    for manifest in manifests:
        if manifest.register:
            manifest.register(container)
    return container, manifests


async def start(container: Container, manifests: Sequence[ModuleManifest]) -> None:
    connection = container.resolve(MongoConnection)
    await connection.ping()
    for manifest in manifests:
        if manifest.ensure_indexes:
            await manifest.ensure_indexes(connection.db)
    for manifest in manifests:
        if manifest.on_startup:
            await manifest.on_startup(container)


async def stop(container: Container, manifests: Sequence[ModuleManifest] = ()) -> None:
    for manifest in manifests:
        if manifest.on_shutdown:
            await manifest.on_shutdown(container)
    await container.resolve(MongoConnection).close()
