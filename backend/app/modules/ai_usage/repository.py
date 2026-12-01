from datetime import datetime, timedelta
from typing import Any

from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import utcnow
from app.core.db import Database, Document, ensure_ttl_index
from app.core.pagination import PageParams
from app.core.repository import MongoRepository
from app.modules.ai_usage.models import PricingDocument, QuotaDocument, QuotaLimits
from app.modules.ai_usage.public import UsageLogView

LOGS = "ai_usage_logs"
PAYLOADS = "ai_payload_logs"
DAILY = "ai_usage_daily"
COUNTERS = "ai_quota_counters"

SUM_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_write_tokens",
    "cache_read_tokens",
    "cost_usd",
)
GROUPABLE = ("date", "user_id", "feature", "model", "provider")


class UsageLogsRepository:
    def __init__(self, db: Database) -> None:
        self.collection = db[LOGS]
        self.payloads = db[PAYLOADS]
        self.daily = db[DAILY]
        self.counters = db[COUNTERS]

    async def insert(self, data: Document) -> str:
        return str((await self.collection.insert_one(data)).inserted_id)

    async def insert_payload(self, log_id: str, prompt: str | None, response: str | None) -> None:
        await self.payloads.insert_one(
            {"log_id": log_id, "prompt": prompt, "response": response, "created_at": utcnow()}
        )

    async def increment_counter(
        self, user_id: str, period: str, period_key: str, tokens: int, cost: float
    ) -> None:
        await self.counters.update_one(
            {"user_id": user_id, "period": period, "period_key": period_key},
            {
                "$inc": {"tokens": tokens, "cost_usd": cost, "requests": 1},
                "$setOnInsert": {"created_at": utcnow()},
            },
            upsert=True,
        )

    async def counter(self, user_id: str, period: str, period_key: str) -> Document | None:
        return await self.counters.find_one(
            {"user_id": user_id, "period": period, "period_key": period_key}
        )

    async def search_logs(
        self, query: Document, params: PageParams
    ) -> tuple[list[UsageLogView], int]:
        cursor = (
            self.collection.find(query)
            .sort("created_at", DESCENDING)
            .skip(params.skip)
            .limit(params.page_size)
        )
        docs = await cursor.to_list(length=params.page_size)
        total = await self.collection.count_documents(query)
        return [UsageLogView.model_validate({**d, "id": str(d["_id"])}) for d in docs], total

    @staticmethod
    def _group_stage(group_by: list[str], date_field: Any) -> Document:
        group_id = {key: (date_field if key == "date" else f"${key}") for key in group_by}
        return {
            "$group": {
                "_id": group_id,
                "requests": {"$sum": 1},
                "errors": {"$sum": {"$cond": [{"$in": ["$status", ["error", "refused"]]}, 1, 0]}},
                "cache_hits": {"$sum": {"$cond": [{"$eq": ["$status", "cache_hit"]}, 1, 0]}},
                "latency_ms_sum": {"$sum": "$latency_ms"},
                **{field: {"$sum": f"${field}"} for field in SUM_FIELDS},
            }
        }

    async def aggregate_raw(
        self, start: datetime, end: datetime, group_by: list[str], match: Document, tz: str
    ) -> list[Document]:
        date_field = {
            "$dateToString": {"format": "%Y-%m-%d", "date": "$created_at", "timezone": tz}
        }
        pipeline = [
            {"$match": {"created_at": {"$gte": start, "$lt": end}, **match}},
            self._group_stage(group_by, date_field),
        ]
        return await (await self.collection.aggregate(pipeline)).to_list(length=None)

    async def rollup(self, start: datetime, end: datetime, tz: str) -> None:
        """Recomputes whole local days into the daily summary; safe to run repeatedly."""
        date_field = {
            "$dateToString": {"format": "%Y-%m-%d", "date": "$created_at", "timezone": tz}
        }
        keys = ["date", "user_id", "feature", "model", "provider"]
        pipeline: list[Document] = [
            {"$match": {"created_at": {"$gte": start, "$lt": end}}},
            self._group_stage(keys, date_field),
            {
                "$replaceWith": {
                    "$mergeObjects": [
                        "$_id",
                        {
                            "requests": "$requests",
                            "errors": "$errors",
                            "cache_hits": "$cache_hits",
                            "latency_ms_sum": "$latency_ms_sum",
                            **{field: f"${field}" for field in SUM_FIELDS},
                        },
                    ]
                }
            },
            {
                "$merge": {
                    "into": DAILY,
                    "on": keys,
                    "whenMatched": "replace",
                    "whenNotMatched": "insert",
                }
            },
        ]
        await (await self.collection.aggregate(pipeline)).to_list(length=None)

    async def aggregate_daily(
        self, first_day: str, last_day: str, group_by: list[str], match: Document
    ) -> list[Document]:
        pipeline = [
            {"$match": {"date": {"$gte": first_day, "$lte": last_day}, **match}},
            {
                "$group": {
                    "_id": {key: f"${key}" for key in group_by},
                    "requests": {"$sum": "$requests"},
                    "errors": {"$sum": "$errors"},
                    "cache_hits": {"$sum": "$cache_hits"},
                    "latency_ms_sum": {"$sum": "$latency_ms_sum"},
                    **{field: {"$sum": f"${field}"} for field in SUM_FIELDS},
                }
            },
        ]
        return await (await self.daily.aggregate(pipeline)).to_list(length=None)


class PricingRepository(MongoRepository[PricingDocument]):
    collection_name = "model_pricing"
    model = PricingDocument

    async def current(self, provider: str, model: str, at: datetime) -> PricingDocument | None:
        doc = await self.collection.find_one(
            {"provider": provider, "model": model, "effective_from": {"$lte": at}},
            sort=[("effective_from", DESCENDING)],
        )
        return self._to_model(doc)

    async def list_current(self) -> list[PricingDocument]:
        pipeline: list[Document] = [
            {"$sort": {"effective_from": -1}},
            {
                "$group": {
                    "_id": {"provider": "$provider", "model": "$model"},
                    "doc": {"$first": "$$ROOT"},
                }
            },
            {"$replaceWith": "$doc"},
            {"$sort": {"provider": 1, "model": 1}},
        ]
        docs = await (await self.collection.aggregate(pipeline)).to_list(length=None)
        return [PricingDocument.model_validate(d) for d in docs]

    async def insert(self, data: Document) -> PricingDocument:
        return await self._insert(data)

    async def insert_if_missing(self, data: Document) -> bool:
        result = await self.collection.update_one(
            {"provider": data["provider"], "model": data["model"]},
            {"$setOnInsert": data},
            upsert=True,
        )
        return result.upserted_id is not None


class QuotasRepository(MongoRepository[QuotaDocument]):
    collection_name = "ai_quotas"
    model = QuotaDocument

    async def get(self, owner: str) -> QuotaDocument | None:
        return await self._find_one({"owner": owner})

    async def upsert(self, owner: str, limits: QuotaLimits) -> QuotaDocument:
        doc = await self.collection.find_one_and_update(
            {"owner": owner},
            {"$set": {"limits": limits.model_dump(), "updated_at": utcnow()}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return QuotaDocument.model_validate(doc)

    async def insert_if_missing(self, owner: str, limits: QuotaLimits) -> None:
        await self.collection.update_one(
            {"owner": owner},
            {
                "$setOnInsert": {
                    "owner": owner,
                    "limits": limits.model_dump(),
                    "updated_at": utcnow(),
                }
            },
            upsert=True,
        )

    async def delete(self, owner: str) -> None:
        await self.collection.delete_one({"owner": owner})

    async def overrides(self, exclude_owner: str) -> list[QuotaDocument]:
        docs = await self.collection.find({"owner": {"$ne": exclude_owner}}).to_list(length=None)
        return [QuotaDocument.model_validate(d) for d in docs]


async def ensure_indexes(
    db: Database, log_retention_days: int, payload_retention_days: int
) -> None:
    logs = db[LOGS]
    await logs.create_index([("created_at", DESCENDING)])
    await logs.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    await logs.create_index([("feature", ASCENDING), ("created_at", DESCENDING)])
    await ensure_ttl_index(db, LOGS, "created_at", timedelta(days=log_retention_days))
    await ensure_ttl_index(db, PAYLOADS, "created_at", timedelta(days=payload_retention_days))
    await db[DAILY].create_index(
        [("date", 1), ("user_id", 1), ("feature", 1), ("model", 1), ("provider", 1)], unique=True
    )
    await db[COUNTERS].create_index([("user_id", 1), ("period", 1), ("period_key", 1)], unique=True)
    await db[PricingRepository.collection_name].create_index(
        [("provider", 1), ("model", 1), ("effective_from", -1)]
    )
    await db[QuotasRepository.collection_name].create_index("owner", unique=True)
