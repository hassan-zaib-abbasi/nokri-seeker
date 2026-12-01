from app.core.clock import utcnow
from app.core.db import Database, Document

VECTORS = "embeddings"
QUEUE = "embedding_queue"
STATE = "embedding_state"
STATE_ID = "global"


class EmbeddingsRepository:
    def __init__(self, db: Database) -> None:
        self.vectors = db[VECTORS]
        self.queue = db[QUEUE]
        self.state = db[STATE]

    async def get_many(self, keys: list[str]) -> dict[str, list[float]]:
        cursor = self.vectors.find({"_id": {"$in": keys}}, {"vector": 1})
        return {doc["_id"]: doc["vector"] async for doc in cursor}

    async def put(self, key: str, model: str, vector: list[float]) -> None:
        await self.vectors.update_one(
            {"_id": key},
            {"$set": {"model": model, "vector": vector, "created_at": utcnow()}},
            upsert=True,
        )

    async def enqueue(self, items: list[tuple[str, str]], model: str) -> None:
        for key, text in items:
            await self.queue.update_one(
                {"_id": key},
                {"$setOnInsert": {"text": text, "model": model, "created_at": utcnow()}},
                upsert=True,
            )

    async def next_batch(self, model: str, limit: int) -> list[Document]:
        cursor = self.queue.find({"model": model}).sort("created_at", 1).limit(limit)
        return await cursor.to_list(length=limit)

    async def dequeue(self, keys: list[str]) -> None:
        await self.queue.delete_many({"_id": {"$in": keys}})

    async def queue_size(self) -> int:
        return await self.queue.count_documents({})

    async def get_state(self) -> Document:
        return await self.state.find_one({"_id": STATE_ID}) or {}

    async def set_state(
        self, degraded: bool, reason: str | None, ms_per_text: float | None
    ) -> None:
        await self.state.update_one(
            {"_id": STATE_ID},
            {
                "$set": {
                    "degraded": degraded,
                    "reason": reason,
                    "ms_per_text": ms_per_text,
                    "updated_at": utcnow(),
                }
            },
            upsert=True,
        )


async def ensure_indexes(db: Database) -> None:
    await db[QUEUE].create_index([("model", 1), ("created_at", 1)])
