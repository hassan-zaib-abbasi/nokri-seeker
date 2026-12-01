import re
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import TypeVar

import anyio

from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationAppError
from app.core.registry import Registry

SAFE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/_.-]*$")


StorageT = TypeVar("StorageT", bound="FileStorage")


class FileStorage(ABC):
    @classmethod
    @abstractmethod
    def from_settings(cls: type[StorageT], settings: Settings) -> StorageT: ...

    @abstractmethod
    async def put(self, key: str, data: bytes) -> None: ...

    @abstractmethod
    async def get(self, key: str) -> bytes: ...

    @abstractmethod
    async def delete(self, key: str) -> None: ...

    @abstractmethod
    async def exists(self, key: str) -> bool: ...


file_storages: Registry[type[FileStorage]] = Registry("file storage")


def new_storage_key(namespace: str, extension: str) -> str:
    return f"{namespace}/{uuid.uuid4().hex}.{extension.lower().lstrip('.')}"


@file_storages.register("local")
class LocalFileStorage(FileStorage):
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    @classmethod
    def from_settings(cls, settings: Settings) -> "LocalFileStorage":
        return cls(settings.STORAGE_LOCAL_ROOT)

    def _path(self, key: str) -> Path:
        if not SAFE_KEY.match(key) or ".." in key.split("/"):
            raise ValidationAppError("Invalid storage key", code="invalid_storage_key")
        path = (self._root / key).resolve()
        if self._root not in path.parents:
            raise ValidationAppError("Invalid storage key", code="invalid_storage_key")
        return path

    async def put(self, key: str, data: bytes) -> None:
        path = self._path(key)
        await anyio.Path(path.parent).mkdir(parents=True, exist_ok=True)
        await anyio.Path(path).write_bytes(data)

    async def get(self, key: str) -> bytes:
        path = anyio.Path(self._path(key))
        if not await path.exists():
            raise NotFoundError("File not found")
        return await path.read_bytes()

    async def delete(self, key: str) -> None:
        path = anyio.Path(self._path(key))
        if await path.exists():
            await path.unlink()

    async def exists(self, key: str) -> bool:
        return await anyio.Path(self._path(key)).exists()
