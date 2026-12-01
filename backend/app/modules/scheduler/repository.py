import socket
import uuid
from datetime import datetime, timedelta

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError

from app.core.clock import utcnow
from app.core.db import Database, Document, ensure_ttl_index
from app.core.pagination import PageParams

LOCKS = "scheduler_locks"
RUNS = "job_runs"
OWNER = f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"


class SchedulerRepository:
    def __init__(self, db: Database) -> None:
        self.locks = db[LOCKS]
        self.runs = db[RUNS]

    async def acquire(self, name: str, ttl_seconds: int) -> bool:
        """One worker per job at a time; an expired lock (crashed worker) can be taken over."""
        now = utcnow()
        try:
            await self.locks.find_one_and_update(
                {"name": name, "$or": [{"expires_at": {"$lte": now}}, {"owner": OWNER}]},
                {"$set": {"owner": OWNER, "expires_at": now + timedelta(seconds=ttl_seconds)}},
                upsert=True,
            )
        except DuplicateKeyError:
            return False
        return True

    async def release(self, name: str) -> None:
        await self.locks.delete_one({"name": name, "owner": OWNER})

    async def start_run(self, name: str, trigger: str) -> str:
        result = await self.runs.insert_one(
            {
                "name": name,
                "trigger": trigger,
                "status": "running",
                "started_at": utcnow(),
                "finished_at": None,
                "duration_ms": None,
                "error": None,
            }
        )
        return str(result.inserted_id)

    async def finish_run(self, run_id: str, started_at: datetime, error: str | None) -> None:
        finished = utcnow()
        await self.runs.update_one(
            {"_id": ObjectId(run_id)},
            {
                "$set": {
                    "status": "failed" if error else "succeeded",
                    "finished_at": finished,
                    "duration_ms": (finished - started_at).total_seconds() * 1000,
                    "error": error,
                }
            },
        )

    async def recent_runs(
        self, name: str | None, status: str | None, params: PageParams
    ) -> tuple[list[Document], int]:
        query: Document = {}
        if name:
            query["name"] = name
        if status:
            query["status"] = status
        cursor = (
            self.runs.find(query)
            .sort("started_at", DESCENDING)
            .skip(params.skip)
            .limit(params.page_size)
        )
        return await cursor.to_list(length=params.page_size), await self.runs.count_documents(query)

    async def last_run(self, name: str) -> Document | None:
        return await self.runs.find_one({"name": name}, sort=[("started_at", DESCENDING)])

    async def count_failed_since(self, since: datetime) -> int:
        return await self.runs.count_documents({"status": "failed", "started_at": {"$gte": since}})


async def ensure_indexes(db: Database, retention_days: int) -> None:
    await db[LOCKS].create_index("name", unique=True)
    runs = db[RUNS]
    await runs.create_index([("name", 1), ("started_at", DESCENDING)])
    await runs.create_index([("status", 1), ("started_at", DESCENDING)])
    await ensure_ttl_index(db, RUNS, "started_at", timedelta(days=retention_days))
