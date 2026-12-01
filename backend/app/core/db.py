from datetime import timedelta
from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

Document = dict[str, Any]
Database = AsyncDatabase[Document]


class MongoConnection:
    def __init__(self, uri: str, db_name: str, server_selection_timeout_ms: int) -> None:
        self._client: AsyncMongoClient[Document] = AsyncMongoClient(
            uri, serverSelectionTimeoutMS=server_selection_timeout_ms, tz_aware=True
        )
        self._db_name = db_name

    @property
    def db(self) -> Database:
        return self._client[self._db_name]

    async def ping(self) -> None:
        await self._client.admin.command("ping")

    async def close(self) -> None:
        await self._client.close()


async def ensure_ttl_index(db: Database, collection: str, field: str, ttl: timedelta) -> None:
    """Creates the TTL index, or updates its expiry in place when the retention changed."""
    seconds = int(ttl.total_seconds())
    name = f"{field}_ttl"
    existing = {ix["name"]: ix async for ix in await db[collection].list_indexes()}
    if name in existing and existing[name].get("expireAfterSeconds") != seconds:
        await db.command(
            {"collMod": collection, "index": {"name": name, "expireAfterSeconds": seconds}}
        )
    elif name not in existing:
        await db[collection].create_index(field, name=name, expireAfterSeconds=seconds)
