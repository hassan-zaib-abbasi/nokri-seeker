from datetime import datetime
from typing import Any

from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.errors import NotFoundError
from app.core.repository import MongoRepository
from app.modules.ai.models import ModelRouteDocument, PromptTemplateDocument, RouteSettings


class RoutesRepository(MongoRepository[ModelRouteDocument]):
    collection_name = "ai_model_routes"
    model = ModelRouteDocument

    async def get(self, feature: str) -> ModelRouteDocument | None:
        return await self._find_one({"feature": feature})

    async def list_all(self) -> list[ModelRouteDocument]:
        docs = await self.collection.find().sort("feature", ASCENDING).to_list(length=None)
        return [ModelRouteDocument.model_validate(d) for d in docs]

    async def insert_if_missing(self, data: Document) -> None:
        await self.collection.update_one(
            {"feature": data["feature"]}, {"$setOnInsert": data}, upsert=True
        )

    async def update_settings(self, feature: str, settings: RouteSettings) -> ModelRouteDocument:
        doc = await self.collection.find_one_and_update(
            {"feature": feature},
            {"$set": {"settings": settings.model_dump(), "updated_at": utcnow()}},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            raise NotFoundError("Unknown AI feature")
        return ModelRouteDocument.model_validate(doc)


class PromptsRepository(MongoRepository[PromptTemplateDocument]):
    collection_name = "ai_prompt_templates"
    model = PromptTemplateDocument

    async def active(self, key: str) -> PromptTemplateDocument | None:
        return await self._find_one({"key": key, "active": True})

    async def versions(self, key: str) -> list[PromptTemplateDocument]:
        docs = await self.collection.find({"key": key}).sort("version", DESCENDING).to_list(None)
        return [PromptTemplateDocument.model_validate(d) for d in docs]

    async def list_active(self) -> list[PromptTemplateDocument]:
        docs = await self.collection.find({"active": True}).sort("key", ASCENDING).to_list(None)
        return [PromptTemplateDocument.model_validate(d) for d in docs]

    async def latest_version(self, key: str) -> int:
        doc = await self.collection.find_one({"key": key}, sort=[("version", DESCENDING)])
        return int(doc["version"]) if doc else 0

    async def insert(self, data: Document) -> PromptTemplateDocument:
        return await self._insert(data)

    async def activate(self, key: str, version: int) -> PromptTemplateDocument:
        target = await self._find_one({"key": key, "version": version})
        if target is None:
            raise NotFoundError("Prompt version not found")
        await self.collection.update_many({"key": key}, {"$set": {"active": False}})
        await self.collection.update_one(
            {"key": key, "version": version}, {"$set": {"active": True}}
        )
        return target.model_copy(update={"active": True})


class AICacheRepository:
    def __init__(self, db: Database) -> None:
        self.collection = db["ai_cache"]

    async def get(self, key: str) -> Document | None:
        return await self.collection.find_one({"key": key, "expires_at": {"$gt": utcnow()}})

    async def put(
        self, key: str, feature: str, payload: dict[str, Any], expires_at: datetime
    ) -> None:
        await self.collection.update_one(
            {"key": key},
            {
                "$set": {
                    "key": key,
                    "feature": feature,
                    "payload": payload,
                    "created_at": utcnow(),
                    "expires_at": expires_at,
                }
            },
            upsert=True,
        )


async def ensure_indexes(db: Database) -> None:
    await db[RoutesRepository.collection_name].create_index("feature", unique=True)
    prompts = db[PromptsRepository.collection_name]
    await prompts.create_index([("key", 1), ("version", -1)], unique=True)
    await prompts.create_index([("key", 1), ("active", 1)])
    cache = db["ai_cache"]
    await cache.create_index("key", unique=True)
    await cache.create_index("expires_at", expireAfterSeconds=0)
