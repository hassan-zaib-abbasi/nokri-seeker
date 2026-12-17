import uuid

from app.core.clock import utcnow
from app.core.errors import ValidationAppError
from app.core.events import EventBus
from app.core.logging import get_logger
from app.core.pagination import Page, PageParams
from app.core.storage import FileStorage, new_storage_key
from app.modules.documents.events import DOCUMENT_STORED
from app.modules.documents.models import DocumentDocument
from app.modules.documents.public import (
    DocumentKind,
    DocumentSort,
    DocumentSource,
    DocumentView,
    StoredFile,
)
from app.modules.documents.repository import DocumentsRepository
from app.modules.documents.toolkit.models import DocumentFormatError, ParsedDocument
from app.modules.documents.toolkit.service import DocumentToolkit
from app.modules.documents.validation import MIME_TYPES, UploadRules, validate_upload

logger = get_logger(__name__)
CONVERSION_TARGETS = ["pdf", "docx", "txt"]


def _view(doc: DocumentDocument) -> DocumentView:
    return DocumentView(
        **doc.model_dump(exclude={"parsed", "storage_key", "user_id"}), pages=doc.pages
    )


class DocumentsService:
    def __init__(
        self,
        repository: DocumentsRepository,
        storage: FileStorage,
        toolkit: DocumentToolkit,
        events: EventBus,
        rules: UploadRules,
        max_text_chars: int,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._toolkit = toolkit
        self._events = events
        self._rules = rules
        self._max_text_chars = max_text_chars

    async def upload(
        self,
        user_id: str,
        filename: str,
        data: bytes,
        kind: DocumentKind,
        group_id: str | None,
    ) -> DocumentView:
        stem, extension = validate_upload(filename, data, self._rules)
        return await self._store(
            user_id, stem, kind, extension, data, DocumentSource.UPLOAD, group_id
        )

    async def store_generated(
        self,
        user_id: str,
        name: str,
        kind: DocumentKind,
        extension: str,
        data: bytes,
        group_id: str | None = None,
    ) -> DocumentView:
        return await self._store(
            user_id, name, kind, extension, data, DocumentSource.GENERATED, group_id
        )

    async def _store(
        self,
        user_id: str,
        name: str,
        kind: DocumentKind,
        extension: str,
        data: bytes,
        source: DocumentSource,
        group_id: str | None,
    ) -> DocumentView:
        version = 1
        if group_id:
            version = await self._repository.next_version(user_id, group_id)
            await self._repository.demote_group(user_id, group_id)
        parsed, parse_error = await self._parse(data, extension)
        storage_key = new_storage_key(f"users/{user_id}/documents", extension)
        await self._storage.put(storage_key, data)
        now = utcnow()
        doc = await self._repository.insert_owned(
            user_id,
            {
                "name": name,
                "kind": kind.value,
                "extension": extension,
                "mime": MIME_TYPES.get(extension, "application/octet-stream"),
                "size": len(data),
                "storage_key": storage_key,
                "group_id": group_id or uuid.uuid4().hex,
                "version": version,
                "is_latest": True,
                "source": source.value,
                "parsed": parsed.model_dump() if parsed else None,
                "parse_error": parse_error,
                "created_at": now,
                "updated_at": now,
            },
        )
        await self._events.publish(
            DOCUMENT_STORED,
            user_id=user_id,
            document_id=doc.id,
            kind=kind.value,
            source=source.value,
        )
        return _view(doc)

    async def _parse(self, data: bytes, extension: str) -> tuple[ParsedDocument | None, str | None]:
        try:
            parsed = await self._toolkit.read(data, extension)
        except DocumentFormatError as exc:
            logger.warning("document_parse_failed", extension=extension, error=str(exc))
            return None, str(exc)
        if len(parsed.text) > self._max_text_chars:
            parsed = parsed.model_copy(update={"text": parsed.text[: self._max_text_chars]})
        return parsed, None

    async def search(
        self,
        user_id: str,
        kind: DocumentKind | None,
        search: str | None,
        params: PageParams,
        sort: DocumentSort = DocumentSort.UPDATED,
        descending: bool = True,
    ) -> Page[DocumentView]:
        docs, total = await self._repository.list_latest(
            user_id, kind, search, params, sort, descending
        )
        return Page(
            items=[_view(d) for d in docs],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    async def get(self, user_id: str, document_id: str) -> DocumentView:
        return _view(await self._repository.get_owned(user_id, document_id))

    async def versions(self, user_id: str, document_id: str) -> list[DocumentView]:
        doc = await self._repository.get_owned(user_id, document_id)
        return [_view(v) for v in await self._repository.versions(user_id, doc.group_id)]

    async def get_file(self, user_id: str, document_id: str) -> StoredFile:
        doc = await self._repository.get_owned(user_id, document_id)
        return StoredFile(document=_view(doc), data=await self._storage.get(doc.storage_key))

    async def get_parsed(self, user_id: str, document_id: str) -> ParsedDocument:
        doc = await self._repository.get_owned(user_id, document_id)
        if doc.parsed is None:
            raise ValidationAppError(
                doc.parse_error or "This document could not be read", code="document_unreadable"
            )
        return doc.parsed

    async def latest_of_kind(self, user_id: str, kind: DocumentKind) -> DocumentView | None:
        doc = await self._repository.latest_of_kind(user_id, kind)
        return _view(doc) if doc else None

    async def count_for_user(self, user_id: str) -> int:
        return await self._repository.count(user_id)

    async def rename(self, user_id: str, document_id: str, name: str) -> DocumentView:
        doc = await self._repository.update_owned(
            user_id, document_id, {"name": name.strip(), "updated_at": utcnow()}
        )
        return _view(doc)

    async def delete_version(self, user_id: str, document_id: str) -> None:
        doc = await self._repository.get_owned(user_id, document_id)
        await self._repository.delete_owned(user_id, document_id)
        await self._storage.delete(doc.storage_key)
        if doc.is_latest:
            await self._repository.promote_newest(user_id, doc.group_id)

    async def delete_group(self, user_id: str, document_id: str) -> None:
        doc = await self._repository.get_owned(user_id, document_id)
        for key in await self._repository.delete_group(user_id, doc.group_id):
            await self._storage.delete(key)

    def conversion_targets(self, extension: str) -> list[str]:
        return self._toolkit.conversion_targets(extension, CONVERSION_TARGETS)

    async def convert(self, user_id: str, document_id: str, target: str) -> DocumentView:
        doc = await self._repository.get_owned(user_id, document_id)
        if target not in self.conversion_targets(doc.extension):
            raise ValidationAppError(
                f"Cannot convert .{doc.extension} to .{target}", code="conversion_unsupported"
            )
        data = await self._toolkit.convert(
            await self._storage.get(doc.storage_key), doc.extension, target
        )
        return await self._store(
            user_id, doc.name, doc.kind, target, data, DocumentSource.CONVERTED, None
        )
