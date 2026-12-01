from enum import Enum

from pymongo import ReturnDocument

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.repository import MongoRepository, to_object_id
from app.modules.auth.models import RefreshTokenDocument


class RevokeReason(str, Enum):
    ROTATED = "rotated"
    LOGOUT = "logout"
    REUSE_DETECTED = "reuse_detected"
    SESSIONS_INVALIDATED = "sessions_invalidated"


class RefreshTokensRepository(MongoRepository[RefreshTokenDocument]):
    collection_name = "refresh_tokens"
    model = RefreshTokenDocument

    async def insert(self, data: Document) -> RefreshTokenDocument:
        return await self._insert(data)

    async def find_by_hash(self, token_hash: str) -> RefreshTokenDocument | None:
        return await self._find_one({"token_hash": token_hash})

    async def claim_for_rotation(self, token_hash: str) -> RefreshTokenDocument | None:
        """Atomically revoke an active token so two concurrent refreshes cannot both succeed."""
        doc = await self.collection.find_one_and_update(
            {"token_hash": token_hash, "revoked_at": None},
            {"$set": {"revoked_at": utcnow(), "revoked_reason": RevokeReason.ROTATED.value}},
            return_document=ReturnDocument.BEFORE,
        )
        return self._to_model(doc)

    async def mark_replaced(self, token_id: str, replaced_by: str) -> None:
        await self.collection.update_one(
            {"_id": to_object_id(token_id)}, {"$set": {"replaced_by": replaced_by}}
        )

    async def revoke_family(self, family_id: str, reason: RevokeReason) -> None:
        await self._revoke({"family_id": family_id}, reason)

    async def revoke_for_user(self, user_id: str, reason: RevokeReason) -> None:
        await self._revoke({"user_id": user_id}, reason)

    async def _revoke(self, query: Document, reason: RevokeReason) -> None:
        await self.collection.update_many(
            {**query, "revoked_at": None},
            {"$set": {"revoked_at": utcnow(), "revoked_reason": reason.value}},
        )


async def ensure_indexes(db: Database) -> None:
    tokens = db[RefreshTokensRepository.collection_name]
    await tokens.create_index("token_hash", unique=True)
    await tokens.create_index("family_id")
    await tokens.create_index("user_id")
    await tokens.create_index("expires_at", expireAfterSeconds=0)
