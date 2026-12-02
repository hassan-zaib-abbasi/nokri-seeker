from datetime import datetime
from typing import Any, ClassVar

from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.errors import NotFoundError
from app.core.pagination import PageParams
from app.core.repository import OwnedRepository, to_object_id
from app.modules.automation.models import (
    AppliedJob,
    AutomationRule,
    AutomationRun,
    AutomationSettings,
    RunItem,
)

RULES = "automation_rules"
RUNS = "automation_runs"
SETTINGS = "automation_settings"
APPLIED = "automation_applied"
ACTIVE_STATUSES = ("queued", "running")


class RulesRepository(OwnedRepository[AutomationRule]):
    collection_name: ClassVar[str] = RULES
    model = AutomationRule

    async def all_for(self, user_id: str, only_enabled: bool) -> list[AutomationRule]:
        query: Document = {"user_id": user_id}
        if only_enabled:
            query["enabled"] = True
        cursor = self.collection.find(query).sort([("priority", ASCENDING), ("_id", ASCENDING)])
        return [AutomationRule.model_validate(d) for d in await cursor.to_list(length=200)]


class RunsRepository(OwnedRepository[AutomationRun]):
    collection_name: ClassVar[str] = RUNS
    model = AutomationRun

    async def active_for(self, user_id: str) -> AutomationRun | None:
        return await self._find_one({"user_id": user_id, "status": {"$in": list(ACTIVE_STATUSES)}})

    async def get_any(self, run_id: str) -> AutomationRun:
        doc = await self.collection.find_one({"_id": to_object_id(run_id)})
        if doc is None:
            raise NotFoundError("Run not found")
        return AutomationRun.model_validate(doc)

    async def queued(self, limit: int) -> list[AutomationRun]:
        cursor = self.collection.find({"status": "queued"}).sort("created_at", ASCENDING)
        return [AutomationRun.model_validate(d) for d in await cursor.to_list(length=limit)]

    async def recent(self, user_id: str, params: PageParams) -> tuple[list[AutomationRun], int]:
        return await self.list_owned(user_id, params, sort=[("created_at", DESCENDING)])

    async def patch(self, run_id: str, changes: dict[str, Any]) -> AutomationRun:
        doc = await self.collection.find_one_and_update(
            {"_id": to_object_id(run_id)},
            {"$set": changes},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            raise NotFoundError("Run not found")
        return AutomationRun.model_validate(doc)

    async def append_log(self, run_id: str, line: str) -> None:
        stamp = utcnow().strftime("%H:%M:%S")
        await self.collection.update_one(
            {"_id": to_object_id(run_id)}, {"$push": {"log": f"[{stamp}] {line}"}}
        )

    async def add_item(self, run_id: str, item: RunItem) -> None:
        await self.collection.update_one(
            {"_id": to_object_id(run_id)},
            {"$push": {"items": item.model_dump(by_alias=True)}},
        )

    async def update_item(self, run_id: str, item_id: str, changes: dict[str, Any]) -> None:
        sets = {f"items.$.{key}": value for key, value in changes.items()}
        sets["items.$.updated_at"] = utcnow()
        result = await self.collection.update_one(
            {"_id": to_object_id(run_id), "items._id": item_id}, {"$set": sets}
        )
        if result.matched_count == 0:
            raise NotFoundError("Run item not found")

    async def bump_stat(self, run_id: str, key: str, by: int = 1) -> None:
        await self.collection.update_one(
            {"_id": to_object_id(run_id)}, {"$inc": {f"stats.{key}": by}}
        )

    async def delete_finished_before(self, before: datetime) -> int:
        result = await self.collection.delete_many(
            {"status": {"$nin": list(ACTIVE_STATUSES)}, "created_at": {"$lt": before}}
        )
        return int(result.deleted_count)


class SettingsRepository(OwnedRepository[AutomationSettings]):
    collection_name: ClassVar[str] = SETTINGS
    model = AutomationSettings

    async def for_user(self, user_id: str) -> AutomationSettings | None:
        return await self._find_one({"user_id": user_id})

    async def upsert(self, user_id: str, cdp_url: str, daily_cap: int) -> AutomationSettings:
        doc = await self.collection.find_one_and_update(
            {"user_id": user_id},
            {"$set": {"cdp_url": cdp_url, "daily_cap": daily_cap, "updated_at": utcnow()}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return AutomationSettings.model_validate(doc)


class AppliedRepository(OwnedRepository[AppliedJob]):
    collection_name: ClassVar[str] = APPLIED
    model = AppliedJob

    async def seen_ids(self, user_id: str, external_ids: list[str]) -> set[str]:
        cursor = self.collection.find(
            {"user_id": user_id, "external_id": {"$in": external_ids}}, {"external_id": 1}
        )
        return {str(d["external_id"]) for d in await cursor.to_list(length=len(external_ids))}

    async def count_since(self, user_id: str, since: datetime) -> int:
        return await self.collection.count_documents(
            {"user_id": user_id, "applied_at": {"$gte": since}}
        )


async def ensure_indexes(db: Database) -> None:
    await db[RULES].create_index([("user_id", ASCENDING), ("priority", ASCENDING)])
    await db[RUNS].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await db[RUNS].create_index([("status", ASCENDING), ("created_at", ASCENDING)])
    await db[SETTINGS].create_index("user_id", unique=True)
    await db[APPLIED].create_index(
        [("user_id", ASCENDING), ("external_id", ASCENDING)], unique=True
    )
    await db[APPLIED].create_index([("user_id", ASCENDING), ("applied_at", DESCENDING)])
