import re

from pymongo import DESCENDING

from app.core.db import Database, Document
from app.core.pagination import PageParams
from app.core.repository import MongoRepository
from app.modules.audit.models import AuditLogDocument
from app.modules.audit.public import AuditFilters


class AuditRepository(MongoRepository[AuditLogDocument]):
    collection_name = "audit_logs"
    model = AuditLogDocument

    async def insert(self, data: Document) -> None:
        await self.collection.insert_one(data)

    async def search(
        self, filters: AuditFilters, params: PageParams
    ) -> tuple[list[AuditLogDocument], int]:
        query: Document = {
            field: value
            for field, value in filters.model_dump(exclude={"date_from", "date_to"}).items()
            if value is not None and field not in ("action_prefix", "source")
        }
        if filters.action_prefix:
            query["action"] = {"$regex": f"^{re.escape(filters.action_prefix)}"}
        if filters.source:
            query["changes.source"] = filters.source
        date_range: Document = {}
        if filters.date_from:
            date_range["$gte"] = filters.date_from
        if filters.date_to:
            date_range["$lte"] = filters.date_to
        if date_range:
            query["created_at"] = date_range
        return await self._find_page(query, params, [("created_at", DESCENDING)])


async def ensure_indexes(db: Database) -> None:
    logs = db[AuditRepository.collection_name]
    await logs.create_index([("created_at", DESCENDING)])
    await logs.create_index([("actor_id", 1), ("created_at", DESCENDING)])
    await logs.create_index([("target_type", 1), ("target_id", 1), ("created_at", DESCENDING)])
    await logs.create_index("action")
