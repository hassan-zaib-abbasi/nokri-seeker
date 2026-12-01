from app.core.config import Settings
from app.core.container import Container
from app.core.modules import ModuleManifest
from app.modules.admin.permissions import PERMISSIONS
from app.modules.admin.router import router
from app.modules.admin.service import AdminUsersService
from app.modules.audit.public import AuditPort
from app.modules.users.public import UsersPort


def register(container: Container) -> None:
    def build(c: Container) -> AdminUsersService:
        settings = c.resolve(Settings)
        return AdminUsersService(
            users=c.resolve(UsersPort),  # type: ignore[type-abstract]
            audit=c.resolve(AuditPort),  # type: ignore[type-abstract]
            container=c,
            admin_role_key=settings.ADMIN_ROLE_KEY,
            recent_actions_limit=settings.ADMIN_ACTIVITY_RECENT_LIMIT,
        )

    container.register(AdminUsersService, build)


manifest = ModuleManifest(
    name="admin",
    required=True,
    depends_on=["users", "audit", "roles"],
    admin_routers=[router],
    permissions=PERMISSIONS,
    register=register,
)
