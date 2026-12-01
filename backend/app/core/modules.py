import importlib
import pkgutil
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from types import ModuleType

from fastapi import APIRouter

from app.core.container import Container
from app.core.db import Database


@dataclass(frozen=True)
class PermissionSpec:
    key: str
    description: str


@dataclass(frozen=True)
class ScheduledJob:
    """Runs in the worker process. interval_setting names the Settings field holding minutes."""

    name: str
    interval_setting: str
    handler: Callable[[Container], Awaitable[None]]


@dataclass(frozen=True)
class ModuleManifest:
    name: str
    required: bool = False
    depends_on: Sequence[str] = ()
    routers: Sequence[APIRouter] = ()
    admin_routers: Sequence[APIRouter] = ()
    permissions: Sequence[PermissionSpec] = ()
    register: Callable[[Container], None] | None = None
    on_startup: Callable[[Container], Awaitable[None]] | None = None
    on_shutdown: Callable[[Container], Awaitable[None]] | None = None
    ensure_indexes: Callable[[Database], Awaitable[None]] | None = None
    scheduled_jobs: Sequence[ScheduledJob] = ()
    extras: dict[str, object] = field(default_factory=dict)


class ModuleConfigurationError(Exception):
    pass


def discover_manifests(package: ModuleType) -> list[ModuleManifest]:
    manifests: list[ModuleManifest] = []
    for info in sorted(pkgutil.iter_modules(package.__path__), key=lambda i: i.name):
        if not info.ispkg or info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{package.__name__}.{info.name}.manifest")
        manifests.append(module.manifest)
    return manifests


def select_enabled(
    manifests: Sequence[ModuleManifest], disabled: Sequence[str]
) -> list[ModuleManifest]:
    disabled_set = set(disabled)
    known = {m.name for m in manifests}
    unknown = disabled_set - known
    if unknown:
        raise ModuleConfigurationError(f"Unknown modules in DISABLED_MODULES: {sorted(unknown)}")
    blocked = [m.name for m in manifests if m.required and m.name in disabled_set]
    if blocked:
        raise ModuleConfigurationError(f"Required modules cannot be disabled: {blocked}")
    enabled = [m for m in manifests if m.name not in disabled_set]
    enabled_names = {m.name for m in enabled}
    for manifest in enabled:
        missing = [dep for dep in manifest.depends_on if dep not in enabled_names]
        if missing:
            raise ModuleConfigurationError(
                f"Module '{manifest.name}' depends on disabled modules: {missing}"
            )
    return enabled


@dataclass(frozen=True)
class JobCatalog:
    jobs: Sequence[ScheduledJob]

    @classmethod
    def from_manifests(cls, manifests: Sequence[ModuleManifest]) -> "JobCatalog":
        return cls([job for manifest in manifests for job in manifest.scheduled_jobs])

    def get(self, name: str) -> ScheduledJob | None:
        return next((job for job in self.jobs if job.name == name), None)


@dataclass(frozen=True)
class PermissionCatalog:
    permissions: Sequence[PermissionSpec]

    @classmethod
    def from_manifests(cls, manifests: Sequence[ModuleManifest]) -> "PermissionCatalog":
        return cls([perm for manifest in manifests for perm in manifest.permissions])
