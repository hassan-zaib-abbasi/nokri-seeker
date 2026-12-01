from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import CurrentPrincipal, require_permissions
from app.core.config import Settings
from app.core.container import Container, provide
from app.core.db import MongoConnection
from app.core.modules import ModuleManifest, PermissionSpec
from app.modules.system_settings.public import FxPort, SystemSettingsPort
from app.modules.system_settings.service import SettingView, SystemSettingsService, fx_providers

SETTINGS_MANAGE = "settings:manage"
PUBLIC_KEYS = (
    "alerts.interval_options_minutes",
    "alerts.default_min_score",
    "matching.default_min_score",
)

admin_router = APIRouter(
    prefix="/settings",
    tags=["admin: settings"],
    dependencies=[Depends(require_permissions(SETTINGS_MANAGE))],
)
router = APIRouter(prefix="/settings", tags=["settings"])
ServiceDep = Annotated[SystemSettingsService, Depends(provide(SystemSettingsService))]
FxDep = Annotated[FxPort, Depends(provide(FxPort))]


class SettingUpdate(BaseModel):
    value: Any


@admin_router.get("", response_model=list[SettingView])
async def list_settings(service: ServiceDep) -> list[SettingView]:
    return await service.list()


@admin_router.put("/{key}", response_model=SettingView)
async def update_setting(key: str, body: SettingUpdate, service: ServiceDep) -> SettingView:
    return await service.set(key, body.value)


@admin_router.post("/{key}/reset", response_model=SettingView)
async def reset_setting(key: str, service: ServiceDep) -> SettingView:
    return await service.reset(key)


@router.get("/public")
async def public_settings(_: CurrentPrincipal, service: ServiceDep, fx: FxDep) -> dict[str, Any]:
    """Non-sensitive values the UI needs (alert schedules, defaults, FX rate)."""
    return {
        **{key: await service.get(key) for key in PUBLIC_KEYS},
        "fx.usd_to_pkr": await fx.usd_to_pkr(),
    }


def register(container: Container) -> None:
    def build(c: Container) -> SystemSettingsService:
        s = c.resolve(Settings)
        return SystemSettingsService(
            c.resolve(MongoConnection).db, s.SEED_DIR, s.SYSTEM_SETTINGS_CACHE_SECONDS
        )

    def build_fx(c: Container) -> Any:
        s = c.resolve(Settings)
        return fx_providers.get(s.FX_RATE_PROVIDER)(
            settings=c.resolve(SystemSettingsService),
            url=s.FX_API_URL,
            cache_hours=s.FX_CACHE_HOURS,
            user_agent=s.HTTP_USER_AGENT,
        )

    container.register(SystemSettingsService, build)
    container.register(SystemSettingsPort, lambda c: c.resolve(SystemSettingsService))  # type: ignore[type-abstract]
    container.register(FxPort, build_fx)  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    await container.resolve(SystemSettingsService).seed()


manifest = ModuleManifest(
    name="system_settings",
    required=True,
    routers=[router],
    admin_routers=[admin_router],
    permissions=[
        PermissionSpec(SETTINGS_MANAGE, "Edit system settings (matching weights, FX, schedules)")
    ],
    register=register,
    on_startup=on_startup,
)
