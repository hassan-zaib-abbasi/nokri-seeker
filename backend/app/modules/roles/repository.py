from collections.abc import Sequence

from pymongo import ASCENDING

from app.core.clock import utcnow
from app.core.db import Database
from app.core.repository import MongoRepository
from app.modules.roles.models import RoleDocument


class RolesRepository(MongoRepository[RoleDocument]):
    collection_name = "roles"
    model = RoleDocument

    async def list_all(self) -> list[RoleDocument]:
        docs = await self.collection.find().sort("key", ASCENDING).to_list(length=None)
        return [RoleDocument.model_validate(doc) for doc in docs]

    async def find_by_keys(self, keys: Sequence[str]) -> list[RoleDocument]:
        docs = await self.collection.find({"key": {"$in": list(keys)}}).to_list(length=None)
        return [RoleDocument.model_validate(doc) for doc in docs]

    async def insert_if_missing(
        self, key: str, name: str, description: str, permissions: list[str], is_system: bool
    ) -> bool:
        now = utcnow()
        result = await self.collection.update_one(
            {"key": key},
            {
                "$setOnInsert": {
                    "key": key,
                    "name": name,
                    "description": description,
                    "permissions": permissions,
                    "is_system": is_system,
                    "created_at": now,
                    "updated_at": now,
                }
            },
            upsert=True,
        )
        return result.upserted_id is not None


async def ensure_indexes(db: Database) -> None:
    await db[RolesRepository.collection_name].create_index("key", unique=True)
