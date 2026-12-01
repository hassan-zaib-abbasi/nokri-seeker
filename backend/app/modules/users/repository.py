import re
from typing import Any

from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.errors import ConflictError, NotFoundError
from app.core.pagination import PageParams
from app.core.repository import MongoRepository, to_object_id
from app.modules.users.models import UserDocument
from app.modules.users.public import UserFilters, UserStatus


def normalize_email(email: str) -> str:
    return email.strip().lower()


class UsersRepository(MongoRepository[UserDocument]):
    collection_name = "users"
    model = UserDocument

    async def get(self, user_id: str) -> UserDocument:
        user = await self._find_one({"_id": to_object_id(user_id)})
        if user is None:
            raise NotFoundError("User not found")
        return user

    async def find_by_email(self, email: str) -> UserDocument | None:
        return await self._find_one({"email": normalize_email(email)})

    async def insert(self, data: Document) -> UserDocument:
        try:
            return await self._insert({**data, "email": normalize_email(data["email"])})
        except DuplicateKeyError as exc:
            raise ConflictError(
                "A user with this email already exists", code="email_taken"
            ) from exc

    async def update(
        self, user_id: str, changes: dict[str, Any], increment: dict[str, int] | None = None
    ) -> UserDocument:
        operation: Document = {"$set": {**changes, "updated_at": utcnow()}}
        if increment:
            operation["$inc"] = increment
        doc = await self.collection.find_one_and_update(
            {"_id": to_object_id(user_id)}, operation, return_document=ReturnDocument.AFTER
        )
        if doc is None:
            raise NotFoundError("User not found")
        return UserDocument.model_validate(doc)

    async def delete(self, user_id: str) -> None:
        result = await self.collection.delete_one({"_id": to_object_id(user_id)})
        if result.deleted_count == 0:
            raise NotFoundError("User not found")

    async def search(
        self, filters: UserFilters, params: PageParams
    ) -> tuple[list[UserDocument], int]:
        query: Document = {}
        if filters.search:
            pattern = re.compile(re.escape(filters.search.strip()), re.IGNORECASE)
            query["$or"] = [{"email": pattern}, {"full_name": pattern}]
        if filters.status:
            query["status"] = filters.status.value
        if filters.role:
            query["roles"] = filters.role
        return await self._find_page(query, params, [("created_at", -1)])

    async def count_active_with_role(self, role: str, excluding: str | None = None) -> int:
        query: Document = {"roles": role, "status": UserStatus.ACTIVE.value}
        if excluding:
            query["_id"] = {"$ne": to_object_id(excluding)}
        return await self.collection.count_documents(query)

    async def count_by_status(self) -> dict[UserStatus, int]:
        rows = await (
            await self.collection.aggregate([{"$group": {"_id": "$status", "count": {"$sum": 1}}}])
        ).to_list(length=None)
        counts = {status: 0 for status in UserStatus}
        for row in rows:
            counts[UserStatus(row["_id"])] = row["count"]
        return counts


async def ensure_indexes(db: Database) -> None:
    users = db[UsersRepository.collection_name]
    await users.create_index("email", unique=True)
    await users.create_index([("roles", ASCENDING), ("status", ASCENDING)])
    await users.create_index("created_at")
