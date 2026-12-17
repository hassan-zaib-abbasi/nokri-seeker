from typing import Annotated, Any, ClassVar, Generic, TypeVar

from bson import ObjectId
from bson.errors import InvalidId
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from pymongo.asynchronous.collection import AsyncCollection

from app.core.db import Database, Document
from app.core.errors import NotFoundError
from app.core.pagination import PageParams

ObjectIdStr = Annotated[str, BeforeValidator(str)]


class MongoModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: ObjectIdStr = Field(alias="_id")


ModelT = TypeVar("ModelT", bound=MongoModel)


def to_object_id(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError) as exc:
        raise NotFoundError("Resource not found") from exc


class MongoRepository(Generic[ModelT]):
    collection_name: ClassVar[str]
    model: type[ModelT]

    def __init__(self, db: Database) -> None:
        self.collection: AsyncCollection[Document] = db[self.collection_name]

    def _to_model(self, doc: Document | None) -> ModelT | None:
        return self.model.model_validate(doc) if doc else None

    async def _find_one(self, query: Document) -> ModelT | None:
        return self._to_model(await self.collection.find_one(query))

    async def _find_page(
        self,
        query: Document,
        params: PageParams,
        sort: list[tuple[str, int]],
        collation: Document | None = None,
    ) -> tuple[list[ModelT], int]:
        cursor = self.collection.find(query, collation=collation)
        cursor = cursor.sort(sort).skip(params.skip).limit(params.page_size)
        docs = await cursor.to_list(length=params.page_size)
        total = await self.collection.count_documents(query)
        return [self.model.model_validate(doc) for doc in docs], total

    async def _insert(self, data: Document) -> ModelT:
        result = await self.collection.insert_one(data)
        return self.model.model_validate({**data, "_id": result.inserted_id})


class OwnedRepository(MongoRepository[ModelT]):
    """Every query is scoped to the owner, so callers cannot read across users by accident."""

    owner_field: ClassVar[str] = "user_id"

    def _scoped(self, owner_id: str, query: Document | None = None) -> Document:
        return {**(query or {}), self.owner_field: owner_id}

    async def get_owned(self, owner_id: str, item_id: str) -> ModelT:
        item = await self._find_one(self._scoped(owner_id, {"_id": to_object_id(item_id)}))
        if item is None:
            raise NotFoundError("Resource not found")
        return item

    async def list_owned(
        self,
        owner_id: str,
        params: PageParams,
        query: Document | None = None,
        sort: list[tuple[str, int]] | None = None,
        collation: Document | None = None,
    ) -> tuple[list[ModelT], int]:
        return await self._find_page(
            self._scoped(owner_id, query), params, sort or [("_id", -1)], collation
        )

    async def insert_owned(self, owner_id: str, data: Document) -> ModelT:
        return await self._insert(self._scoped(owner_id, data))

    async def update_owned(self, owner_id: str, item_id: str, changes: dict[str, Any]) -> ModelT:
        doc = await self.collection.find_one_and_update(
            self._scoped(owner_id, {"_id": to_object_id(item_id)}),
            {"$set": changes},
            return_document=True,
        )
        if doc is None:
            raise NotFoundError("Resource not found")
        return self.model.model_validate(doc)

    async def delete_owned(self, owner_id: str, item_id: str) -> None:
        result = await self.collection.delete_one(
            self._scoped(owner_id, {"_id": to_object_id(item_id)})
        )
        if result.deleted_count == 0:
            raise NotFoundError("Resource not found")
