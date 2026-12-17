import re
from typing import Any

from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.errors import ConflictError, NotFoundError
from app.core.pagination import PageParams
from app.core.repository import MongoRepository, OwnedRepository, to_object_id
from app.modules.documents.models import DocumentDocument, TemplateDocument
from app.modules.documents.public import DocumentKind, DocumentSort, TemplateKind

_SORT_FIELDS = {
    DocumentSort.NAME: "name",
    DocumentSort.KIND: "kind",
    DocumentSort.VERSION: "version",
    DocumentSort.SIZE: "size",
    DocumentSort.UPDATED: "updated_at",
}


class DocumentsRepository(OwnedRepository[DocumentDocument]):
    collection_name = "documents"
    model = DocumentDocument

    async def list_latest(
        self,
        owner_id: str,
        kind: DocumentKind | None,
        search: str | None,
        params: PageParams,
        sort: DocumentSort = DocumentSort.UPDATED,
        descending: bool = True,
    ) -> tuple[list[DocumentDocument], int]:
        query: Document = {"is_latest": True}
        if kind:
            query["kind"] = kind.value
        if search:
            query["name"] = {"$regex": re.escape(search), "$options": "i"}
        field = _SORT_FIELDS[sort]
        direction = DESCENDING if descending else ASCENDING
        # _id breaks ties so paging stays stable when values repeat (same kind, version...).
        order = [(field, direction), ("_id", direction)]
        # Strength 2 compares case-insensitively, so "alpha" sorts before "Beta".
        collation = {"locale": "en", "strength": 2} if sort is DocumentSort.NAME else None
        return await self.list_owned(owner_id, params, query, order, collation)

    async def versions(self, owner_id: str, group_id: str) -> list[DocumentDocument]:
        cursor = self.collection.find(self._scoped(owner_id, {"group_id": group_id})).sort(
            "version", DESCENDING
        )
        return [DocumentDocument.model_validate(doc) for doc in await cursor.to_list(length=None)]

    async def next_version(self, owner_id: str, group_id: str) -> int:
        latest = await self.collection.find_one(
            self._scoped(owner_id, {"group_id": group_id}), sort=[("version", DESCENDING)]
        )
        if latest is None:
            raise NotFoundError("Document group not found")
        return int(latest["version"]) + 1

    async def demote_group(self, owner_id: str, group_id: str) -> None:
        await self.collection.update_many(
            self._scoped(owner_id, {"group_id": group_id}), {"$set": {"is_latest": False}}
        )

    async def promote_newest(self, owner_id: str, group_id: str) -> None:
        newest = await self.collection.find_one(
            self._scoped(owner_id, {"group_id": group_id}), sort=[("version", DESCENDING)]
        )
        if newest:
            await self.collection.update_one({"_id": newest["_id"]}, {"$set": {"is_latest": True}})

    async def latest_of_kind(self, owner_id: str, kind: DocumentKind) -> DocumentDocument | None:
        doc = await self.collection.find_one(
            self._scoped(owner_id, {"kind": kind.value, "is_latest": True}),
            sort=[("updated_at", DESCENDING)],
        )
        return self._to_model(doc)

    async def count(self, owner_id: str) -> int:
        return await self.collection.count_documents(self._scoped(owner_id, {"is_latest": True}))

    async def delete_group(self, owner_id: str, group_id: str) -> list[str]:
        docs = await self.versions(owner_id, group_id)
        await self.collection.delete_many(self._scoped(owner_id, {"group_id": group_id}))
        return [doc.storage_key for doc in docs]


class TemplatesRepository(MongoRepository[TemplateDocument]):
    collection_name = "document_templates"
    model = TemplateDocument

    async def find_all(
        self, kind: TemplateKind | None, active_only: bool
    ) -> list[TemplateDocument]:
        query: Document = {}
        if kind:
            query["kind"] = kind.value
        if active_only:
            query["active"] = True
        docs = await self.collection.find(query).sort([("kind", 1), ("name", 1)]).to_list(None)
        return [TemplateDocument.model_validate(doc) for doc in docs]

    async def get(self, template_id: str) -> TemplateDocument:
        template = await self._find_one({"_id": to_object_id(template_id)})
        if template is None:
            raise NotFoundError("Template not found")
        return template

    async def find_by_key(self, key: str) -> TemplateDocument | None:
        return await self._find_one({"key": key, "active": True})

    async def default_for(self, kind: TemplateKind) -> TemplateDocument | None:
        return await self._find_one({"kind": kind.value, "active": True, "is_default": True})

    async def insert(self, data: Document) -> TemplateDocument:
        try:
            return await self._insert(data)
        except DuplicateKeyError as exc:
            raise ConflictError("A template with this key already exists") from exc

    async def insert_if_missing(self, data: Document) -> bool:
        result = await self.collection.update_one(
            {"key": data["key"]}, {"$setOnInsert": data}, upsert=True
        )
        return result.upserted_id is not None

    async def update(self, template_id: str, changes: dict[str, Any]) -> TemplateDocument:
        doc = await self.collection.find_one_and_update(
            {"_id": to_object_id(template_id)},
            {"$set": {**changes, "updated_at": utcnow()}, "$inc": {"version": 1}},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            raise NotFoundError("Template not found")
        return TemplateDocument.model_validate(doc)

    async def clear_default(self, kind: TemplateKind, except_id: str) -> None:
        await self.collection.update_many(
            {"kind": kind.value, "_id": {"$ne": to_object_id(except_id)}},
            {"$set": {"is_default": False}},
        )


async def ensure_indexes(db: Database) -> None:
    docs = db[DocumentsRepository.collection_name]
    await docs.create_index([("user_id", ASCENDING), ("is_latest", ASCENDING), ("updated_at", -1)])
    await docs.create_index([("user_id", ASCENDING), ("group_id", ASCENDING), ("version", -1)])
    templates = db[TemplatesRepository.collection_name]
    await templates.create_index("key", unique=True)
    await templates.create_index([("kind", ASCENDING), ("active", ASCENDING)])
