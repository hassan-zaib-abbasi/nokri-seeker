from app.core.container import Container
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest
from app.modules.audit.permissions import PERMISSIONS
from app.modules.audit.public import AuditPort
from app.modules.audit.repository import AuditRepository, ensure_indexes
from app.modules.audit.router import admin_router, router
from app.modules.audit.service import AuditService


def register(container: Container) -> None:
    container.register(
        AuditPort,  # type: ignore[type-abstract]
        lambda c: AuditService(AuditRepository(c.resolve(MongoConnection).db)),
    )


manifest = ModuleManifest(
    name="audit",
    required=True,
    routers=[router],
    admin_routers=[admin_router],
    permissions=PERMISSIONS,
    register=register,
    ensure_indexes=ensure_indexes,
)
