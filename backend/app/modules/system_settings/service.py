import json
import time
from datetime import timedelta
from pathlib import Path
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, TypeAdapter

from app.core.clock import utcnow
from app.core.db import Database
from app.core.errors import NotFoundError, ValidationAppError
from app.core.logging import get_logger
from app.core.registry import Registry

logger = get_logger(__name__)
SEED_FILE = "system_settings.json"
COLLECTION = "system_settings"


class SettingSeed(BaseModel):
    key: str
    group: str
    description: str
    value: Any


class SettingView(SettingSeed):
    default: Any
    updated_at: Any = None


def _same_shape(default: Any, value: Any) -> bool:
    """New values must keep the seeded type so code reading them never breaks."""
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(default, bool) and isinstance(value, bool)
    if isinstance(default, (int, float)):
        return isinstance(value, (int, float))
    if isinstance(default, dict):
        return (
            isinstance(value, dict)
            and set(value) == set(default)
            and all(_same_shape(default[k], value[k]) for k in default)
        )
    if isinstance(default, list):
        return (
            isinstance(value, list) and all(_same_shape(default[0], v) for v in value)
            if default
            else isinstance(value, list)
        )
    return isinstance(value, type(default))


class SystemSettingsService:
    def __init__(self, db: Database, seed_dir: Path, cache_seconds: int) -> None:
        self._collection = db[COLLECTION]
        self._seeds = {
            s.key: s
            for s in TypeAdapter(list[SettingSeed]).validate_python(
                json.loads((seed_dir / SEED_FILE).read_text("utf-8"))
            )
        }
        self._cache_seconds = cache_seconds
        self._cache: tuple[float, dict[str, Any]] = (0.0, {})

    async def seed(self) -> None:
        await self._collection.create_index("key", unique=True)
        stored = {d["key"]: d["value"] async for d in self._collection.find()}
        for seed in self._seeds.values():
            if seed.key in stored and _same_shape(seed.value, stored[seed.key]):
                continue
            if seed.key in stored:
                logger.warning("system_setting_format_migrated", key=seed.key)
            await self._collection.update_one(
                {"key": seed.key},
                {"$set": {"key": seed.key, "value": seed.value, "updated_at": utcnow()}},
                upsert=True,
            )
        self._cache = (0.0, {})

    async def _values(self) -> dict[str, Any]:
        loaded_at, values = self._cache
        if time.monotonic() - loaded_at > self._cache_seconds or not values:
            values = {d["key"]: d["value"] async for d in self._collection.find()}
            self._cache = (time.monotonic(), values)
        return values

    async def get(self, key: str) -> Any:
        if key not in self._seeds:
            raise KeyError(f"Unknown setting {key}")
        return (await self._values()).get(key, self._seeds[key].value)

    async def list(self) -> list[SettingView]:
        values = {d["key"]: d async for d in self._collection.find()}
        return [
            SettingView(
                **seed.model_dump(exclude={"value"}),
                value=values.get(key, {}).get("value", seed.value),
                default=seed.value,
                updated_at=values.get(key, {}).get("updated_at"),
            )
            for key, seed in self._seeds.items()
        ]

    async def set(self, key: str, value: Any) -> SettingView:
        seed = self._seeds.get(key)
        if seed is None:
            raise NotFoundError("Unknown setting")
        if not _same_shape(seed.value, value):
            raise ValidationAppError(
                "Value does not match the setting's format",
                code="setting_invalid",
                details={"expected_example": seed.value},
            )
        await self._collection.update_one(
            {"key": key}, {"$set": {"value": value, "updated_at": utcnow()}}, upsert=True
        )
        self._cache = (0.0, {})
        return next(s for s in await self.list() if s.key == key)

    async def reset(self, key: str) -> SettingView:
        seed = self._seeds.get(key)
        if seed is None:
            raise NotFoundError("Unknown setting")
        return await self.set(key, seed.value)


class FxProvider(Protocol):
    async def usd_to_pkr(self) -> float: ...


fx_providers: Registry[type] = Registry("fx provider")


@fx_providers.register("manual")
class ManualFx:
    def __init__(self, settings: SystemSettingsService, **_: Any) -> None:
        self._settings = settings

    async def usd_to_pkr(self) -> float:
        return float(await self._settings.get("fx.usd_to_pkr"))


@fx_providers.register("open_er_api")
class OpenErApiFx(ManualFx):
    """Free daily rates; falls back to the manual rate when the API is unreachable."""

    def __init__(
        self, settings: SystemSettingsService, url: str, cache_hours: int, user_agent: str
    ) -> None:
        super().__init__(settings)
        self._url = url
        self._ttl = timedelta(hours=cache_hours)
        self._user_agent = user_agent
        self._cached: tuple[Any, float] | None = None

    async def usd_to_pkr(self) -> float:
        if self._cached and utcnow() - self._cached[0] < self._ttl:
            return self._cached[1]
        try:
            async with httpx.AsyncClient(
                timeout=10, headers={"User-Agent": self._user_agent}
            ) as http:
                response = await http.get(self._url)
                response.raise_for_status()
                rate = float(response.json()["rates"]["PKR"])
        except Exception as exc:
            logger.warning("fx_rate_unavailable", error=str(exc))
            return await super().usd_to_pkr()
        self._cached = (utcnow(), rate)
        return rate
