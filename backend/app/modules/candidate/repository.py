from typing import Any

from pymongo import ASCENDING, DESCENDING

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.errors import NotFoundError


class VersionedRepository:
    """One document per version; exactly one is_current per user."""

    def __init__(self, db: Database, collection: str) -> None:
        self.collection = db[collection]

    async def current(self, user_id: str) -> Document | None:
        return await self.collection.find_one({"user_id": user_id, "is_current": True})

    async def get_version(self, user_id: str, version: int) -> Document:
        doc = await self.collection.find_one({"user_id": user_id, "version": version})
        if doc is None:
            raise NotFoundError("Version not found")
        return doc

    async def versions(self, user_id: str) -> list[Document]:
        cursor = self.collection.find({"user_id": user_id}, {"content": 0}).sort(
            "version", DESCENDING
        )
        return await cursor.to_list(length=None)

    async def add_version(self, user_id: str, fields: dict[str, Any]) -> Document:
        latest = await self.collection.find_one(
            {"user_id": user_id}, sort=[("version", DESCENDING)]
        )
        version = (latest["version"] if latest else 0) + 1
        await self.collection.update_many({"user_id": user_id}, {"$set": {"is_current": False}})
        doc = {
            "user_id": user_id,
            "version": version,
            "is_current": True,
            "created_at": utcnow(),
            **fields,
        }
        result = await self.collection.insert_one(doc)
        return {**doc, "_id": result.inserted_id}


class DraftsRepository:
    def __init__(self, db: Database) -> None:
        self.collection = db["candidate_profile_drafts"]

    async def put(self, user_id: str, content: dict[str, Any], document_id: str) -> Document:
        doc = {
            "user_id": user_id,
            "content": content,
            "source_document_id": document_id,
            "created_at": utcnow(),
        }
        await self.collection.replace_one({"user_id": user_id}, doc, upsert=True)
        return doc

    async def get(self, user_id: str) -> Document | None:
        return await self.collection.find_one({"user_id": user_id})

    async def delete(self, user_id: str) -> None:
        await self.collection.delete_one({"user_id": user_id})


class SkillsRepository:
    def __init__(self, db: Database) -> None:
        self.collection = db["skills_taxonomy"]

    async def all(self) -> list[Document]:
        return await self.collection.find().to_list(length=None)

    async def insert_if_missing(self, item: Document) -> None:
        await self.collection.update_one(
            {"name": item["name"]},
            {
                "$setOnInsert": {k: v for k, v in item.items() if k != "ambiguous"},
                "$set": {"ambiguous": item.get("ambiguous", [])},
            },
            upsert=True,
        )

    async def upsert(self, item: Document) -> None:
        await self.collection.update_one({"name": item["name"]}, {"$set": item}, upsert=True)


async def ensure_indexes(db: Database) -> None:
    for name in ("candidate_profiles", "candidate_preferences"):
        await db[name].create_index([("user_id", ASCENDING), ("version", DESCENDING)], unique=True)
        await db[name].create_index([("user_id", ASCENDING), ("is_current", ASCENDING)])
    await db["candidate_profile_drafts"].create_index("user_id", unique=True)
    await db["skills_taxonomy"].create_index("name", unique=True)
    await db["skills_taxonomy"].create_index("aliases")
