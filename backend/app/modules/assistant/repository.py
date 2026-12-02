from datetime import datetime
from typing import Any, ClassVar

from pydantic import Field
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.errors import NotFoundError
from app.core.repository import MongoModel, OwnedRepository, to_object_id

KEYS = "mcp_keys"
THREADS = "assistant_threads"
PREFS = "assistant_settings"


class AssistantPrefs(MongoModel):
    user_id: str
    instructions: str = ""
    model_tier: str = "writing"
    effort: str | None = None
    updated_at: datetime


class McpKey(MongoModel):
    user_id: str
    name: str
    prefix: str
    token_hash: str
    scope: str
    created_at: datetime
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None


class Thread(MongoModel):
    user_id: str
    title: str
    status: str = "idle"
    messages: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None
    cost_usd: float = 0.0
    created_at: datetime
    updated_at: datetime


class KeysRepository(OwnedRepository[McpKey]):
    collection_name: ClassVar[str] = KEYS
    model = McpKey

    async def for_user(self, user_id: str) -> list[McpKey]:
        cursor = self.collection.find({"user_id": user_id}).sort("created_at", DESCENDING)
        return [McpKey.model_validate(d) for d in await cursor.to_list(length=100)]

    async def by_hash(self, token_hash: str) -> McpKey | None:
        return await self._find_one({"token_hash": token_hash, "revoked_at": None})

    async def touch(self, key_id: str) -> None:
        await self.collection.update_one(
            {"_id": to_object_id(key_id)}, {"$set": {"last_used_at": utcnow()}}
        )


class ThreadsRepository(OwnedRepository[Thread]):
    collection_name: ClassVar[str] = THREADS
    model = Thread

    async def recent(self, user_id: str, limit: int) -> list[Thread]:
        cursor = (
            self.collection.find({"user_id": user_id}, {"messages": 0})
            .sort("updated_at", DESCENDING)
            .limit(limit)
        )
        return [Thread.model_validate({**d, "messages": []}) for d in await cursor.to_list(limit)]

    async def get_any(self, thread_id: str) -> Thread:
        doc = await self.collection.find_one({"_id": to_object_id(thread_id)})
        if doc is None:
            raise NotFoundError("Conversation not found")
        return Thread.model_validate(doc)

    async def append(
        self,
        thread_id: str,
        messages: list[dict[str, Any]] | None = None,
        events: list[dict[str, Any]] | None = None,
        changes: Document | None = None,
        cost: float = 0.0,
    ) -> None:
        push: Document = {}
        if messages:
            push["messages"] = {"$each": messages}
        if events:
            push["events"] = {"$each": events}
        update: Document = {"$set": {**(changes or {}), "updated_at": utcnow()}}
        if push:
            update["$push"] = push
        if cost:
            update["$inc"] = {"cost_usd": cost}
        await self.collection.update_one({"_id": to_object_id(thread_id)}, update)

    async def claim(self, user_id: str, thread_id: str) -> Thread | None:
        """Mark an idle conversation as working; None when it is already busy."""
        doc = await self.collection.find_one_and_update(
            {"_id": to_object_id(thread_id), "user_id": user_id, "status": {"$ne": "working"}},
            {"$set": {"status": "working", "error": None, "updated_at": utcnow()}},
            return_document=ReturnDocument.AFTER,
        )
        return Thread.model_validate(doc) if doc else None

    async def reset_stuck(self) -> int:
        result = await self.collection.update_many(
            {"status": "working"},
            {"$set": {"status": "error", "error": "Interrupted by a server restart"}},
        )
        return int(result.modified_count)


class PrefsRepository(OwnedRepository[AssistantPrefs]):
    collection_name: ClassVar[str] = PREFS
    model = AssistantPrefs

    async def for_user(self, user_id: str) -> AssistantPrefs | None:
        return await self._find_one({"user_id": user_id})

    async def upsert(self, user_id: str, changes: Document) -> AssistantPrefs:
        doc = await self.collection.find_one_and_update(
            {"user_id": user_id},
            {"$set": {**changes, "updated_at": utcnow()}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return AssistantPrefs.model_validate(doc)


async def ensure_indexes(db: Database) -> None:
    await db[PREFS].create_index("user_id", unique=True)
    await db[KEYS].create_index("token_hash", unique=True)
    await db[KEYS].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await db[THREADS].create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])
