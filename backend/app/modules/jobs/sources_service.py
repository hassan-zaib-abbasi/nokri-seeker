import json
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, TypeAdapter

from app.core.crypto import DecryptionError, SecretBox
from app.core.errors import ValidationAppError
from app.core.logging import get_logger
from app.modules.jobs.models import (
    ConfigValues,
    FieldKind,
    HealthResult,
    HealthStatus,
    SourceDescriptor,
)
from app.modules.jobs.repository import SourcesRepository
from app.modules.jobs.sources.base import JobSource, SourceContext, job_sources

logger = get_logger(__name__)
SOURCES_SEED_FILE = "job_sources.json"
MASK = "••••"


class SourceSeed(BaseModel):
    key: str
    enabled: bool
    config: dict[str, Any]


class FieldValue(BaseModel):
    key: str
    value: Any = None
    has_value: bool = False


class SourceView(BaseModel):
    descriptor: SourceDescriptor
    enabled: bool
    configured: bool
    missing: list[str]
    values: list[FieldValue]
    health: HealthResult | None
    last_sync_at: Any = None
    last_sync_count: int = 0


class UserSourceView(SourceView):
    user_enabled: bool
    uses_own_key: bool


def _mask(value: str) -> str:
    return f"{MASK}{value[-4:]}" if len(value) > 8 else MASK


class SourcesService:
    def __init__(
        self,
        repository: SourcesRepository,
        secrets: SecretBox,
        seed_dir: Path,
        http_factory: Any,
        max_results: int,
        description_max_chars: int,
    ) -> None:
        self._repository = repository
        self._secrets = secrets
        self._seed_dir = seed_dir
        self._http_factory = http_factory
        self._max_results = max_results
        self._description_max_chars = description_max_chars

    async def seed(self) -> None:
        path = self._seed_dir / SOURCES_SEED_FILE
        seeds = (
            TypeAdapter(list[SourceSeed]).validate_python(json.loads(path.read_text("utf-8")))
            if path.exists()
            else []
        )
        seeded = {s.key for s in seeds}
        for seed in seeds:
            await self._repository.insert_if_missing(seed.key, seed.enabled, seed.config)
        for key in job_sources.items():
            if key not in seeded:
                await self._repository.insert_if_missing(key, False, {})

    def adapter(self, key: str) -> JobSource:
        return job_sources.get(key)()

    def _decrypt_all(self, encrypted: dict[str, str]) -> dict[str, str]:
        values = {}
        for key, token in (encrypted or {}).items():
            try:
                values[key] = self._secrets.decrypt(token)
            except DecryptionError:
                logger.warning("job_source_secret_unreadable", field=key)
        return values

    def _view_values(
        self, cls: type[JobSource], config: ConfigValues, secrets: dict[str, str]
    ) -> list[FieldValue]:
        values = []
        for field in cls.fields:
            if field.kind is FieldKind.SECRET:
                secret = secrets.get(field.key)
                values.append(
                    FieldValue(
                        key=field.key,
                        value=_mask(secret) if secret else None,
                        has_value=bool(secret),
                    )
                )
            else:
                value = config.get(field.key)
                values.append(
                    FieldValue(key=field.key, value=value, has_value=value not in (None, "", []))
                )
        return values

    async def effective_config(self, key: str, user_id: str | None) -> ConfigValues:
        doc = await self._repository.get(key)
        config: ConfigValues = {
            **doc.get("config", {}),
            **self._decrypt_all(doc.get("secrets", {})),
        }
        if user_id:
            user = (await self._repository.user_settings_for(user_id)).get(key, {})
            overrides = {**user.get("config", {}), **self._decrypt_all(user.get("secrets", {}))}
            overridable = {f.key for f in job_sources.get(key).fields if f.user_overridable}
            config.update(
                {k: v for k, v in overrides.items() if k in overridable and v not in (None, "", [])}
            )
        return config

    async def list_admin(self) -> list[SourceView]:
        views = []
        for doc in await self._repository.all():
            if doc["key"] not in job_sources.items():
                continue
            cls = job_sources.get(doc["key"])
            secrets = self._decrypt_all(doc.get("secrets", {}))
            config = {**doc.get("config", {}), **secrets}
            views.append(
                SourceView(
                    descriptor=cls.descriptor(),
                    enabled=doc["enabled"],
                    configured=not cls.missing_fields(config),
                    missing=cls.missing_fields(config),
                    values=self._view_values(cls, doc.get("config", {}), secrets),
                    health=(
                        HealthResult.model_validate(doc["health"]) if doc.get("health") else None
                    ),
                    last_sync_at=doc.get("last_sync_at"),
                    last_sync_count=doc.get("last_sync_count", 0),
                )
            )
        return views

    async def list_for_user(self, user_id: str) -> list[UserSourceView]:
        user_settings = await self._repository.user_settings_for(user_id)
        views = []
        for admin_view in await self.list_admin():
            key = admin_view.descriptor.key
            settings = user_settings.get(key, {})
            cls = job_sources.get(key)
            config = await self.effective_config(key, user_id)
            user_secrets = self._decrypt_all(settings.get("secrets", {}))
            overridable = [f for f in cls.fields if f.user_overridable]
            values = self._view_values(cls, settings.get("config", {}), user_secrets)
            views.append(
                UserSourceView(
                    **{
                        **admin_view.model_dump(),
                        "values": [v for v in values if v.key in {f.key for f in overridable}],
                    },
                    user_enabled=settings.get("enabled", True),
                    uses_own_key=bool(user_secrets),
                ).model_copy(
                    update={
                        "configured": not cls.missing_fields(config),
                        "missing": cls.missing_fields(config),
                    }
                )
            )
        return views

    def _split(
        self, cls: type[JobSource], values: dict[str, Any], allowed: set[str] | None
    ) -> tuple[dict[str, Any], dict[str, str]]:
        known = {f.key: f for f in cls.fields}
        unknown = [
            k for k in values if k not in known or (allowed is not None and k not in allowed)
        ]
        if unknown:
            raise ValidationAppError("Unknown or non-editable fields", details={"fields": unknown})
        config, secrets = {}, {}
        for key, value in values.items():
            if known[key].kind is FieldKind.SECRET:
                if value and not str(value).startswith(MASK):
                    secrets[key] = self._secrets.encrypt(str(value))
            elif known[key].kind is FieldKind.LIST and isinstance(value, str):
                config[key] = [v.strip() for v in value.split(",") if v.strip()]
            else:
                config[key] = value
        return config, secrets

    async def update_admin(
        self, key: str, enabled: bool | None, values: dict[str, Any]
    ) -> SourceView:
        cls = job_sources.get(key)
        doc = await self._repository.get(key)
        config, secrets = self._split(cls, values, None)
        changes: dict[str, Any] = {
            "config": {**doc.get("config", {}), **config},
            "secrets": {**doc.get("secrets", {}), **secrets},
        }
        cleared = [
            k
            for k, v in values.items()
            if v in (None, "") and k in {f.key for f in cls.fields if f.kind is FieldKind.SECRET}
        ]
        for k in cleared:
            changes["secrets"].pop(k, None)
        if enabled is not None:
            changes["enabled"] = enabled
        await self._repository.update(key, changes)
        return next(v for v in await self.list_admin() if v.descriptor.key == key)

    async def update_user(
        self, user_id: str, key: str, enabled: bool | None, values: dict[str, Any]
    ) -> UserSourceView:
        cls = job_sources.get(key)
        allowed = {f.key for f in cls.fields if f.user_overridable}
        current = (await self._repository.user_settings_for(user_id)).get(key, {})
        config, secrets = self._split(cls, values, allowed)
        merged_secrets = {**current.get("secrets", {}), **secrets}
        for k, v in values.items():
            if v in (None, "") and k in merged_secrets:
                merged_secrets.pop(k)
        changes: dict[str, Any] = {
            "config": {**current.get("config", {}), **config},
            "secrets": merged_secrets,
        }
        if enabled is not None:
            changes["enabled"] = enabled
        await self._repository.upsert_user_settings(user_id, key, changes)
        return next(v for v in await self.list_for_user(user_id) if v.descriptor.key == key)

    async def test(self, key: str, user_id: str | None) -> HealthResult:
        config = await self.effective_config(key, user_id)
        async with self._http_factory() as http:
            result = await self.adapter(key).health_check(
                SourceContext(config, http, 5, self._description_max_chars)
            )
        if user_id is None:
            await self._repository.update(key, {"health": result.model_dump()})
        return result

    async def check_all(self) -> None:
        for view in await self.list_admin():
            if view.enabled:
                await self.test(view.descriptor.key, None)

    async def searchable_sources(
        self, user_id: str, requested: list[str] | None
    ) -> list[tuple[str, ConfigValues]]:
        user_settings = await self._repository.user_settings_for(user_id)
        chosen = []
        for doc in await self._repository.all():
            key = doc["key"]
            if key not in job_sources.items() or not doc["enabled"]:
                continue
            if requested is not None and key not in requested:
                continue
            if not user_settings.get(key, {}).get("enabled", True):
                continue
            cls = job_sources.get(key)
            if not cls.capabilities.searchable:
                continue
            config = await self.effective_config(key, user_id)
            if cls.missing_fields(config):
                continue
            chosen.append((key, config))
        return chosen

    async def record_sync(self, key: str, count: int) -> None:
        await self._repository.record_sync(key, count)

    def context(self, config: ConfigValues, http: httpx.AsyncClient) -> SourceContext:
        return SourceContext(config, http, self._max_results, self._description_max_chars)

    def health_ok(self, view: SourceView) -> bool:
        return view.health is not None and view.health.status is HealthStatus.OK
