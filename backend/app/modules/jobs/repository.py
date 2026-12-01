import re
from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import utcnow
from app.core.db import Database, Document, ensure_ttl_index
from app.core.errors import NotFoundError
from app.core.repository import to_object_id
from app.modules.jobs.models import WorkMode

SOURCES = "job_sources"
USER_SOURCES = "user_source_settings"
POSTINGS = "job_postings"
STATES = "user_job_states"
FETCH_CACHE = "job_fetch_cache"


def visible_to(user_id: str) -> Document:
    return {"$or": [{"owner_user_id": None}, {"owner_user_id": user_id}]}


class SourcesRepository:
    def __init__(self, db: Database) -> None:
        self.collection = db[SOURCES]
        self.user_settings = db[USER_SOURCES]

    async def all(self) -> list[Document]:
        return await self.collection.find().sort("key", ASCENDING).to_list(length=None)

    async def get(self, key: str) -> Document:
        doc = await self.collection.find_one({"key": key})
        if doc is None:
            raise NotFoundError("Unknown job source")
        return doc

    async def insert_if_missing(self, key: str, enabled: bool, config: dict[str, Any]) -> None:
        await self.collection.update_one(
            {"key": key},
            {
                "$setOnInsert": {
                    "key": key,
                    "enabled": enabled,
                    "config": config,
                    "secrets": {},
                    "health": None,
                    "last_sync_at": None,
                    "last_sync_count": 0,
                    "updated_at": utcnow(),
                }
            },
            upsert=True,
        )

    async def update(self, key: str, changes: dict[str, Any]) -> Document:
        doc = await self.collection.find_one_and_update(
            {"key": key},
            {"$set": {**changes, "updated_at": utcnow()}},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            raise NotFoundError("Unknown job source")
        return doc

    async def record_sync(self, key: str, count: int) -> None:
        await self.collection.update_one(
            {"key": key}, {"$set": {"last_sync_at": utcnow(), "last_sync_count": count}}
        )

    async def user_settings_for(self, user_id: str) -> dict[str, Document]:
        docs = await self.user_settings.find({"user_id": user_id}).to_list(length=None)
        return {d["source_key"]: d for d in docs}

    async def upsert_user_settings(
        self, user_id: str, key: str, changes: dict[str, Any]
    ) -> Document:
        doc = await self.user_settings.find_one_and_update(
            {"user_id": user_id, "source_key": key},
            {
                "$set": {**changes, "updated_at": utcnow()},
                "$setOnInsert": {"user_id": user_id, "source_key": key},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return dict(doc or {})


class PostingsRepository:
    def __init__(self, db: Database) -> None:
        self.collection = db[POSTINGS]
        self.states = db[STATES]
        self.cache = db[FETCH_CACHE]

    async def find_existing(
        self, url_key: str, dedup_key: str, owner: str | None
    ) -> Document | None:
        return await self.collection.find_one(
            {"$or": [{"url_keys": url_key}, {"dedup_key": dedup_key}], "owner_user_id": owner}
        )

    async def fuzzy_candidates(
        self, company_norm: str, since: datetime, owner: str | None
    ) -> list[Document]:
        cursor = self.collection.find(
            {
                "company_norm": company_norm,
                "first_seen_at": {"$gte": since},
                "owner_user_id": owner,
            },
            {"title": 1, "title_norm": 1, "location": 1},
        )
        return await cursor.to_list(length=200)

    async def insert(self, data: Document) -> str:
        return str((await self.collection.insert_one(data)).inserted_id)

    async def merge_source(
        self,
        job_id: ObjectId,
        source_ref: Document,
        url_key: str,
        fresher: dict[str, Any],
        skills: list[str],
    ) -> None:
        await self.collection.update_one(
            {"_id": job_id, "sources.source": {"$ne": source_ref["source"]}},
            {"$push": {"sources": source_ref}},
        )
        await self.collection.update_one(
            {"_id": job_id},
            {
                "$addToSet": {"url_keys": url_key, "skills": {"$each": skills}},
                "$set": {"last_seen_at": utcnow(), **fresher},
            },
        )

    async def get(self, user_id: str, job_id: str) -> Document:
        doc = await self.collection.find_one({"_id": to_object_id(job_id), **visible_to(user_id)})
        if doc is None:
            raise NotFoundError("Job not found")
        return doc

    async def get_many(self, user_id: str, job_ids: list[str]) -> list[Document]:
        ids = [ObjectId(i) for i in job_ids if ObjectId.is_valid(i)]
        docs = await self.collection.find({"_id": {"$in": ids}, **visible_to(user_id)}).to_list(
            None
        )
        order = {i: n for n, i in enumerate(job_ids)}
        return sorted(docs, key=lambda d: order.get(str(d["_id"]), 0))

    async def browse(
        self,
        user_id: str,
        keywords: str,
        location: str | None,
        work_modes: list[WorkMode],
        since: datetime,
        limit: int,
        only_ids: list[ObjectId] | None = None,
    ) -> list[Document]:
        query: Document = {
            **visible_to(user_id),
            "$and": [
                {
                    "$or": [
                        {"posted_at": {"$gte": since}},
                        {"posted_at": None, "first_seen_at": {"$gte": since}},
                    ]
                }
            ],
        }
        if only_ids is not None:
            query["_id"] = {"$in": only_ids}
        for term in [t for t in re.split(r"\s+", keywords.strip()) if t]:
            pattern = {"$regex": re.escape(term), "$options": "i"}
            query["$and"].append(
                {"$or": [{"title": pattern}, {"skills": pattern}, {"description": pattern}]}
            )
        if location:
            query["$and"].append(
                {
                    "$or": [
                        {"location": {"$regex": re.escape(location), "$options": "i"}},
                        {"work_mode": WorkMode.REMOTE.value},
                    ]
                }
            )
        if work_modes:
            query["work_mode"] = {"$in": [m.value for m in work_modes] + [WorkMode.UNKNOWN.value]}
        cursor = self.collection.find(query).sort("posted_at", DESCENDING).limit(limit)
        return await cursor.to_list(length=limit)

    async def get_states(self, user_id: str, job_ids: list[str]) -> dict[str, Document]:
        docs = await self.states.find({"user_id": user_id, "job_id": {"$in": job_ids}}).to_list(
            None
        )
        return {d["job_id"]: d for d in docs}

    async def set_state(self, user_id: str, job_id: str, changes: dict[str, Any]) -> Document:
        doc = await self.states.find_one_and_update(
            {"user_id": user_id, "job_id": job_id},
            {"$set": {**changes, "updated_at": utcnow()}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return dict(doc or {})

    async def saved_ids(self, user_id: str) -> list[str]:
        docs = await self.states.find({"user_id": user_id, "saved": True}, {"job_id": 1}).to_list(
            None
        )
        return [d["job_id"] for d in docs]

    async def hidden_ids(self, user_id: str) -> set[str]:
        docs = await self.states.find({"user_id": user_id, "hidden": True}, {"job_id": 1}).to_list(
            None
        )
        return {d["job_id"] for d in docs}

    async def cached_fetch(self, key: str, max_age: timedelta) -> list[str] | None:
        doc = await self.cache.find_one({"_id": key, "created_at": {"$gte": utcnow() - max_age}})
        return list(doc["job_ids"]) if doc else None

    async def store_fetch(self, key: str, job_ids: list[str]) -> None:
        await self.cache.replace_one(
            {"_id": key}, {"_id": key, "job_ids": job_ids, "created_at": utcnow()}, upsert=True
        )

    async def counts_by_source(self, since: datetime) -> dict[str, int]:
        pipeline: list[Document] = [
            {"$match": {"first_seen_at": {"$gte": since}}},
            {"$unwind": "$sources"},
            {"$group": {"_id": "$sources.source", "count": {"$sum": 1}}},
        ]
        rows = await (await self.collection.aggregate(pipeline)).to_list(length=None)
        return {r["_id"]: r["count"] for r in rows}


async def ensure_indexes(db: Database, fetch_cache_minutes: int) -> None:
    await db[SOURCES].create_index("key", unique=True)
    await db[USER_SOURCES].create_index([("user_id", 1), ("source_key", 1)], unique=True)
    postings = db[POSTINGS]
    await postings.create_index([("dedup_key", 1), ("owner_user_id", 1)])
    await postings.create_index("url_keys")
    await postings.create_index([("company_norm", 1), ("first_seen_at", -1)])
    await postings.create_index([("posted_at", -1)])
    await postings.create_index([("owner_user_id", 1), ("first_seen_at", -1)])
    await db[STATES].create_index([("user_id", 1), ("job_id", 1)], unique=True)
    await db[STATES].create_index([("user_id", 1), ("saved", 1)])
    await ensure_ttl_index(
        db, FETCH_CACHE, "created_at", timedelta(minutes=max(fetch_cache_minutes, 1))
    )
