from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.entitlements import EntitlementsPort
from app.core.modules import ModuleManifest
from app.core.storage import FileStorage
from app.modules.billing.admin_router import admin_router
from app.modules.billing.permissions import PERMISSIONS
from app.modules.billing.public import BillingPort
from app.modules.billing.router import router
from app.modules.billing.service import BillingService
from app.modules.system_settings.public import SystemSettingsPort
from app.modules.users.public import UsersPort


def register(container: Container) -> None:
    container.register(
        BillingService,
        lambda c: BillingService(
            db=c.resolve(MongoConnection).db,
            settings=c.resolve(Settings),
            storage=c.resolve(FileStorage),  # type: ignore[type-abstract]
            users=c.resolve(UsersPort),  # type: ignore[type-abstract]
            system=c.resolve(SystemSettingsPort),  # type: ignore[type-abstract]
        ),
    )
    container.register(BillingPort, lambda c: c.resolve(BillingService))  # type: ignore[type-abstract]
    container.register(EntitlementsPort, lambda c: c.resolve(BillingService))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    service = container.resolve(BillingService)
    await service.ensure_indexes()
    await service.seed()


manifest = ModuleManifest(
    name="billing",
    depends_on=["users", "system_settings", "audit", "ai_usage"],
    routers=[router],
    admin_routers=[admin_router],
    permissions=PERMISSIONS,
    register=register,
    on_startup=on_startup,
)
