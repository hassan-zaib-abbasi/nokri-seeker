from datetime import datetime
from enum import Enum

from pydantic import BaseModel

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.crypto import DecryptionError, SecretBox
from app.core.db import Database
from app.core.errors import NotFoundError, ValidationAppError
from app.modules.ai.providers.base import ai_providers

COLLECTION = "ai_provider_credentials"


class KeySource(str, Enum):
    DATABASE = "database"
    ENV = "env"
    NONE = "none"


class CredentialView(BaseModel):
    provider: str
    source: KeySource
    masked_key: str | None
    env_setting: str | None
    updated_at: datetime | None
    updated_by: str | None


def mask(key: str) -> str:
    return f"{key[:7]}…{key[-4:]}" if len(key) > 14 else "••••"


class CredentialsService:
    """Provider API keys stored encrypted in MongoDB; the .env value is only a fallback."""

    def __init__(self, db: Database, secrets: SecretBox, settings: Settings) -> None:
        self._collection = db[COLLECTION]
        self._secrets = secrets
        self._settings = settings

    async def ensure_indexes(self) -> None:
        await self._collection.create_index("provider", unique=True)

    def _require_provider(self, provider: str) -> None:
        if provider not in ai_providers.items():
            raise NotFoundError("Unknown AI provider")

    async def api_key(self, provider: str) -> str | None:
        doc = await self._collection.find_one({"provider": provider})
        if doc is None:
            return None
        try:
            return self._secrets.decrypt(doc["api_key"])
        except DecryptionError:
            return None

    async def view(self, provider: str) -> CredentialView:
        self._require_provider(provider)
        adapter = ai_providers.get(provider)
        doc = await self._collection.find_one({"provider": provider})
        stored = await self.api_key(provider) if doc else None
        env_key = adapter.env_api_key(self._settings)
        if stored:
            source, shown = KeySource.DATABASE, mask(stored)
        elif env_key:
            source, shown = KeySource.ENV, mask(env_key)
        else:
            source, shown = KeySource.NONE, None
        return CredentialView(
            provider=provider,
            source=source,
            masked_key=shown,
            env_setting=adapter.key_setting,
            updated_at=doc.get("updated_at") if doc else None,
            updated_by=doc.get("updated_by") if doc else None,
        )

    async def list_views(self) -> list[CredentialView]:
        return [await self.view(name) for name in sorted(ai_providers.items())]

    async def save(self, provider: str, api_key: str, actor_email: str) -> CredentialView:
        self._require_provider(provider)
        key = api_key.strip()
        if len(key) < 8 or any(c.isspace() for c in key):
            raise ValidationAppError("That does not look like an API key", code="invalid_api_key")
        await self._collection.update_one(
            {"provider": provider},
            {
                "$set": {
                    "api_key": self._secrets.encrypt(key),
                    "updated_at": utcnow(),
                    "updated_by": actor_email,
                }
            },
            upsert=True,
        )
        return await self.view(provider)

    async def delete(self, provider: str) -> CredentialView:
        self._require_provider(provider)
        await self._collection.delete_one({"provider": provider})
        return await self.view(provider)
