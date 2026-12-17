from datetime import datetime
from enum import Enum
from typing import Any, Protocol

from pydantic import BaseModel

from app.core.pagination import Page, PageParams
from app.modules.documents.toolkit.models import ParsedDocument


class DocumentKind(str, Enum):
    CV = "cv"
    COVER_LETTER = "cover_letter"
    REPORT = "report"
    OTHER = "other"


class DocumentSort(str, Enum):
    NAME = "name"
    KIND = "kind"
    VERSION = "version"
    SIZE = "size"
    UPDATED = "updated"


class DocumentSource(str, Enum):
    UPLOAD = "upload"
    GENERATED = "generated"
    CONVERTED = "converted"


class DocumentView(BaseModel):
    id: str
    name: str
    kind: DocumentKind
    extension: str
    mime: str
    size: int
    group_id: str
    version: int
    is_latest: bool
    source: DocumentSource
    pages: int | None
    created_at: datetime
    updated_at: datetime


class StoredFile(BaseModel):
    document: DocumentView
    data: bytes


class TemplateKind(str, Enum):
    CV = "cv"
    COVER_LETTER = "cover_letter"
    APPLICATION_REPORT = "application_report"
    USAGE_REPORT = "usage_report"
    EMAIL = "email"


class TemplateView(BaseModel):
    id: str
    key: str
    name: str
    kind: TemplateKind
    engine: str
    description: str
    is_default: bool
    active: bool
    version: int
    updated_at: datetime


class DocumentsPort(Protocol):
    async def get(self, user_id: str, document_id: str) -> DocumentView: ...

    async def search(
        self, user_id: str, kind: DocumentKind | None, search: str | None, params: PageParams
    ) -> Page[DocumentView]: ...

    async def get_file(self, user_id: str, document_id: str) -> StoredFile: ...

    async def get_parsed(self, user_id: str, document_id: str) -> ParsedDocument: ...

    async def latest_of_kind(self, user_id: str, kind: DocumentKind) -> DocumentView | None: ...

    async def store_generated(
        self,
        user_id: str,
        name: str,
        kind: DocumentKind,
        extension: str,
        data: bytes,
        group_id: str | None = None,
    ) -> DocumentView: ...

    async def count_for_user(self, user_id: str) -> int: ...


class TemplatesPort(Protocol):
    async def list_templates(
        self, kind: TemplateKind | None, active_only: bool
    ) -> list[TemplateView]: ...

    async def render(
        self, template_key: str | None, kind: TemplateKind, fmt: str, context: dict[str, Any]
    ) -> bytes: ...
