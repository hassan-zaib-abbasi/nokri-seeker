from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest
from app.modules.roles.permissions import PERMISSIONS
from app.modules.roles.public import RolesPort
from app.modules.roles.repository import RolesRepository, ensure_indexes
from app.modules.roles.router import admin_router
from app.modules.roles.service import RolesService

ROLES_SEED_FILE = "roles.json"


def register(container: Container) -> None:
    def build(c: Container) -> RolesService:
        settings = c.resolve(Settings)
        return RolesService(
            RolesRepository(c.resolve(MongoConnection).db),
            settings.SEED_DIR / ROLES_SEED_FILE,
            settings.ROLE_CACHE_TTL_SECONDS,
        )

    container.register(RolesPort, build)  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await container.resolve(RolesPort).seed()  # type: ignore[type-abstract]


manifest = ModuleManifest(
    name="roles",
    required=True,
    admin_routers=[admin_router],
    permissions=PERMISSIONS,
    register=register,
    on_startup=on_startup,
    ensure_indexes=ensure_indexes,
)
