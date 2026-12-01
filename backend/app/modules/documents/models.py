from datetime import datetime
from typing import Any

from app.core.repository import MongoModel
from app.modules.documents.public import DocumentKind, DocumentSource, TemplateKind
from app.modules.documents.toolkit.models import ParsedDocument


class DocumentDocument(MongoModel):
    user_id: str
    name: str
    kind: DocumentKind
    extension: str
    mime: str
    size: int
    storage_key: str
    group_id: str
    version: int
    is_latest: bool
    source: DocumentSource
    parsed: ParsedDocument | None = None
    parse_error: str | None = None
    created_at: datetime
    updated_at: datetime

    @property
    def pages(self) -> int | None:
        return self.parsed.pages if self.parsed else None


class TemplateDocument(MongoModel):
    key: str
    name: str
    kind: TemplateKind
    engine: str
    description: str
    body: str | None = None
    storage_key: str | None = None
    sample_context: dict[str, Any]
    is_default: bool
    active: bool
    version: int
    created_at: datetime
    updated_at: datetime
