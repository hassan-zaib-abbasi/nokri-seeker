import re
from datetime import datetime

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.errors import NotFoundError
from app.core.pagination import PageParams
from app.core.repository import to_object_id

APPLICATIONS = "applications"
REMINDERS = "reminders"


class ApplicationsRepository:
    def __init__(self, db: Database) -> None:
        self.applications = db[APPLICATIONS]
        self.reminders = db[REMINDERS]

    def _owned(self, user_id: str, application_id: str) -> Document:
        return {"_id": to_object_id(application_id), "user_id": user_id}

    async def insert(self, data: Document) -> Document:
        result = await self.applications.insert_one(data)
        return {**data, "_id": result.inserted_id}

    async def get(self, user_id: str, application_id: str) -> Document:
        doc = await self.applications.find_one(self._owned(user_id, application_id))
        if doc is None:
            raise NotFoundError("Application not found")
        return doc

    async def find_by_job(self, user_id: str, job_id: str) -> Document | None:
        return await self.applications.find_one({"user_id": user_id, "job_id": job_id})

    async def update(
        self, user_id: str, application_id: str, changes: Document, push: Document | None = None
    ) -> Document:
        operation: Document = {"$set": {**changes, "updated_at": utcnow()}}
        if push:
            operation["$push"] = push
        doc = await self.applications.find_one_and_update(
            self._owned(user_id, application_id), operation, return_document=ReturnDocument.AFTER
        )
        if doc is None:
            raise NotFoundError("Application not found")
        return doc

    async def pull_note(self, user_id: str, application_id: str, note_id: str) -> Document:
        doc = await self.applications.find_one_and_update(
            self._owned(user_id, application_id),
            {"$pull": {"notes": {"id": note_id}}, "$set": {"updated_at": utcnow()}},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            raise NotFoundError("Application not found")
        return doc

    async def delete(self, user_id: str, application_id: str) -> None:
        result = await self.applications.delete_one(self._owned(user_id, application_id))
        if result.deleted_count == 0:
            raise NotFoundError("Application not found")
        await self.reminders.delete_many({"user_id": user_id, "application_id": application_id})

    async def search(
        self,
        user_id: str,
        statuses: list[str],
        text: str | None,
        params: PageParams | None,
        platforms: list[str] | None = None,
        applied_from: datetime | None = None,
        applied_to: datetime | None = None,
    ) -> tuple[list[Document], int]:
        query: Document = {"user_id": user_id}
        if applied_from or applied_to:
            # applied_to is exclusive; callers pass the day after the last day they want.
            span: Document = {}
            if applied_from:
                span["$gte"] = applied_from
            if applied_to:
                span["$lt"] = applied_to
            query["applied_at"] = span
        if statuses:
            query["status"] = {"$in": statuses}
        if platforms:
            query["platform"] = {"$in": platforms}
        if text:
            pattern = {"$regex": re.escape(text), "$options": "i"}
            query["$or"] = [
                {"job.title": pattern},
                {"job.company": pattern},
                {"platform": pattern},
                {"notes.text": pattern},
            ]
        cursor = self.applications.find(query).sort("updated_at", DESCENDING)
        if params:
            cursor = cursor.skip(params.skip).limit(params.page_size)
        docs = await cursor.to_list(length=None)
        return docs, await self.applications.count_documents(query)

    async def counts_by_platform(self, user_id: str) -> dict[str, int]:
        pipeline: list[Document] = [
            {"$match": {"user_id": user_id}},
            {"$group": {"_id": "$platform", "count": {"$sum": 1}}},
        ]
        rows = await (await self.applications.aggregate(pipeline)).to_list(length=None)
        return {(r["_id"] or "other"): r["count"] for r in rows}

    async def counts_by_status(self, user_id: str | None) -> dict[str, int]:
        match: Document = {"user_id": user_id} if user_id else {}
        pipeline = [{"$match": match}, {"$group": {"_id": "$status", "count": {"$sum": 1}}}]
        rows = await (await self.applications.aggregate(pipeline)).to_list(length=None)
        return {r["_id"]: r["count"] for r in rows}

    async def recent_events(self, user_id: str, limit: int) -> list[Document]:
        pipeline: list[Document] = [
            {"$match": {"user_id": user_id}},
            {"$unwind": "$timeline"},
            {"$sort": {"timeline.at": -1}},
            {"$limit": limit},
            {"$project": {"application_id": {"$toString": "$_id"}, "job": 1, "event": "$timeline"}},
        ]
        return await (await self.applications.aggregate(pipeline)).to_list(length=limit)

    async def count_sent_emails(self, since: datetime) -> int:
        pipeline: list[Document] = [
            {"$unwind": "$timeline"},
            {
                "$match": {
                    "timeline.kind": {"$in": ["email_sent", "follow_up_sent"]},
                    "timeline.at": {"$gte": since},
                }
            },
            {"$count": "n"},
        ]
        rows = await (await self.applications.aggregate(pipeline)).to_list(length=1)
        return int(rows[0]["n"]) if rows else 0

    async def insert_reminder(self, data: Document) -> Document:
        result = await self.reminders.insert_one(data)
        return {**data, "_id": result.inserted_id}

    async def reminders_for(
        self, user_id: str, status: str | None, application_id: str | None
    ) -> list[Document]:
        query: Document = {"user_id": user_id}
        if status:
            query["status"] = status
        if application_id:
            query["application_id"] = application_id
        return await self.reminders.find(query).sort("due_at", ASCENDING).to_list(length=None)

    async def update_reminder(self, user_id: str, reminder_id: str, changes: Document) -> Document:
        doc = await self.reminders.find_one_and_update(
            {"_id": to_object_id(reminder_id), "user_id": user_id},
            {"$set": changes},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            raise NotFoundError("Reminder not found")
        return doc

    async def due_reminders(self, before: datetime) -> list[Document]:
        return await self.reminders.find(
            {"status": "pending", "notified_at": None, "due_at": {"$lte": before}}
        ).to_list(length=None)

    async def mark_notified(self, reminder_id: str) -> None:
        await self.reminders.update_one(
            {"_id": ObjectId(reminder_id)}, {"$set": {"notified_at": utcnow()}}
        )

    async def dismiss_pending(self, user_id: str, application_id: str, kind: str) -> None:
        await self.reminders.update_many(
            {
                "user_id": user_id,
                "application_id": application_id,
                "kind": kind,
                "status": "pending",
            },
            {"$set": {"status": "dismissed"}},
        )

    async def applications_by_ids(self, user_id: str, ids: list[str]) -> dict[str, Document]:
        object_ids = [ObjectId(i) for i in ids if ObjectId.is_valid(i)]
        docs = await self.applications.find(
            {"_id": {"$in": object_ids}, "user_id": user_id}, {"job": 1}
        ).to_list(length=None)
        return {str(d["_id"]): d for d in docs}


async def ensure_indexes(db: Database) -> None:
    apps = db[APPLICATIONS]
    await apps.create_index([("user_id", 1), ("updated_at", -1)])
    await apps.create_index([("user_id", 1), ("status", 1)])
    await apps.create_index([("user_id", 1), ("job_id", 1)])
    reminders = db[REMINDERS]
    await reminders.create_index([("user_id", 1), ("due_at", 1)])
    await reminders.create_index([("status", 1), ("notified_at", 1), ("due_at", 1)])
