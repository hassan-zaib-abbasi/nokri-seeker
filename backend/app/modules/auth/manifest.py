from app.core.auth import PrincipalResolver
from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.events import EventBus
from app.core.modules import ModuleManifest
from app.core.security.tokens import AccessTokenCodec
from app.modules.auth.repository import RefreshTokensRepository, ensure_indexes
from app.modules.auth.router import router
from app.modules.auth.service import AuthService, UserPrincipalResolver
from app.modules.roles.public import RolesPort
from app.modules.users.events import USER_SESSIONS_INVALIDATED
from app.modules.users.public import UsersPort


def register(container: Container) -> None:
    def build_service(c: Container) -> AuthService:
        settings = c.resolve(Settings)
        return AuthService(
            users=c.resolve(UsersPort),  # type: ignore[type-abstract]
            tokens=RefreshTokensRepository(c.resolve(MongoConnection).db),
            codec=c.resolve(AccessTokenCodec),
            refresh_ttl_days=settings.REFRESH_TOKEN_EXPIRE_DAYS,
            refresh_token_bytes=settings.REFRESH_TOKEN_BYTES,
            default_role_key=settings.DEFAULT_USER_ROLE_KEY,
        )

    def build_resolver(c: Container) -> UserPrincipalResolver:
        return UserPrincipalResolver(
            c.resolve(UsersPort),  # type: ignore[type-abstract]
            c.resolve(RolesPort),  # type: ignore[type-abstract]
        )

    container.register(AuthService, build_service)
    container.register(PrincipalResolver, build_resolver)  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    container.resolve(EventBus).subscribe(
        USER_SESSIONS_INVALIDATED, container.resolve(AuthService).on_sessions_invalidated
    )


manifest = ModuleManifest(
    name="auth",
    required=True,
    depends_on=["users", "roles"],
    routers=[router],
    register=register,
    on_startup=on_startup,
    ensure_indexes=ensure_indexes,
)
