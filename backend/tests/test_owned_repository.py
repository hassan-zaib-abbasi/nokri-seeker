from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI

from app.core.db import MongoConnection
from app.core.errors import NotFoundError
from app.core.pagination import PageParams
from app.core.repository import MongoModel, OwnedRepository


class Note(MongoModel):
    user_id: str
    text: str


class NotesRepository(OwnedRepository[Note]):
    collection_name = "test_owned_notes"
    model = Note


@pytest.fixture
async def notes(app: FastAPI) -> AsyncIterator[NotesRepository]:
    repo = NotesRepository(app.state.container.resolve(MongoConnection).db)
    yield repo
    await repo.collection.drop()


async def test_owner_scoping_blocks_cross_user_access(notes: NotesRepository) -> None:
    mine = await notes.insert_owned("alice", {"text": "alice's note"})
    await notes.insert_owned("bob", {"text": "bob's note"})

    assert (await notes.get_owned("alice", mine.id)).text == "alice's note"
    with pytest.raises(NotFoundError):
        await notes.get_owned("bob", mine.id)
    with pytest.raises(NotFoundError):
        await notes.update_owned("bob", mine.id, {"text": "hijacked"})
    with pytest.raises(NotFoundError):
        await notes.delete_owned("bob", mine.id)

    items, total = await notes.list_owned("alice", PageParams(page=1, page_size=10))
    assert total == 1 and items[0].id == mine.id


async def test_owner_field_cannot_be_overridden_by_payload(notes: NotesRepository) -> None:
    sneaky = await notes.insert_owned("alice", {"text": "x", "user_id": "bob"})
    assert sneaky.user_id == "alice"
