from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.events import EventBus
from app.core.modules import ModuleManifest
from app.core.security.passwords import PasswordHasher, PasswordPolicy
from app.modules.roles.public import RolesPort
from app.modules.users.public import UsersPort
from app.modules.users.repository import UsersRepository, ensure_indexes
from app.modules.users.router import router
from app.modules.users.service import UsersService


def register(container: Container) -> None:
    def build(c: Container) -> UsersService:
        settings = c.resolve(Settings)
        return UsersService(
            repository=UsersRepository(c.resolve(MongoConnection).db),
            roles=c.resolve(RolesPort),  # type: ignore[type-abstract]
            hasher=c.resolve(PasswordHasher),
            policy=c.resolve(PasswordPolicy),
            events=c.resolve(EventBus),
            admin_role_key=settings.ADMIN_ROLE_KEY,
            temp_password_length=settings.TEMP_PASSWORD_LENGTH,
        )

    container.register(UsersPort, build)  # type: ignore[type-abstract]


manifest = ModuleManifest(
    name="users",
    required=True,
    depends_on=["roles"],
    routers=[router],
    register=register,
    ensure_indexes=ensure_indexes,
)
