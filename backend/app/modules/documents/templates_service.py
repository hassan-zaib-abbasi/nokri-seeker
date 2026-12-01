import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, TypeAdapter

from app.core.clock import utcnow
from app.core.errors import NotFoundError, ValidationAppError
from app.core.storage import FileStorage, new_storage_key
from app.modules.documents.models import TemplateDocument
from app.modules.documents.public import TemplateKind, TemplateView
from app.modules.documents.repository import TemplatesRepository
from app.modules.documents.toolkit.models import DocumentFormatError, TemplateSource
from app.modules.documents.toolkit.service import DocumentToolkit

TEMPLATE_INDEX_FILE = "index.json"
TEMPLATE_ENGINES = frozenset({"html", "docx"})


class TemplateSeed(BaseModel):
    key: str
    name: str
    kind: TemplateKind
    engine: str
    description: str
    file: str
    is_default: bool
    sample_context_file: str | None = None


class TemplateInput(BaseModel):
    key: str
    name: str
    kind: TemplateKind
    description: str = ""
    body: str
    sample_context: dict[str, Any] = {}
    is_default: bool = False
    active: bool = True


class TemplateChanges(BaseModel):
    name: str | None = None
    description: str | None = None
    body: str | None = None
    sample_context: dict[str, Any] | None = None
    is_default: bool | None = None
    active: bool | None = None


class TemplateDetail(TemplateView):
    body: str | None
    sample_context: dict[str, Any]


def _view(template: TemplateDocument) -> TemplateView:
    return TemplateView.model_validate(template, from_attributes=True)


class TemplatesService:
    def __init__(
        self,
        repository: TemplatesRepository,
        storage: FileStorage,
        toolkit: DocumentToolkit,
        templates_dir: Path,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._toolkit = toolkit
        self._dir = templates_dir / "documents"

    async def seed(self) -> int:
        index = self._dir / TEMPLATE_INDEX_FILE
        if not index.exists():
            return 0
        seeds = TypeAdapter(list[TemplateSeed]).validate_python(
            json.loads(index.read_text(encoding="utf-8"))
        )
        created = 0
        for seed in seeds:
            sample: dict[str, Any] = {}
            if seed.sample_context_file:
                sample = json.loads(
                    (self._dir / seed.sample_context_file).read_text(encoding="utf-8")
                )
            now = utcnow()
            created += await self._repository.insert_if_missing(
                {
                    "key": seed.key,
                    "name": seed.name,
                    "kind": seed.kind.value,
                    "engine": seed.engine,
                    "description": seed.description,
                    "body": (self._dir / seed.file).read_text(encoding="utf-8"),
                    "storage_key": None,
                    "sample_context": sample,
                    "is_default": seed.is_default,
                    "active": True,
                    "version": 1,
                    "created_at": now,
                    "updated_at": now,
                }
            )
        return created

    async def list_templates(
        self, kind: TemplateKind | None, active_only: bool
    ) -> list[TemplateView]:
        return [_view(t) for t in await self._repository.find_all(kind, active_only)]

    async def detail(self, template_id: str) -> TemplateDetail:
        template = await self._repository.get(template_id)
        return TemplateDetail(
            **_view(template).model_dump(),
            body=template.body,
            sample_context=template.sample_context,
        )

    async def create(self, data: TemplateInput) -> TemplateView:
        await self._validate_body(data.body, data.sample_context)
        now = utcnow()
        template = await self._repository.insert(
            {
                **data.model_dump(mode="json"),
                "engine": "html",
                "storage_key": None,
                "version": 1,
                "created_at": now,
                "updated_at": now,
            }
        )
        if template.is_default:
            await self._repository.clear_default(template.kind, template.id)
        return _view(template)

    async def update(self, template_id: str, changes: TemplateChanges) -> TemplateView:
        current = await self._repository.get(template_id)
        values = changes.model_dump(exclude_none=True)
        if "body" in values:
            if current.engine != "html":
                raise ValidationAppError("Only HTML templates have an editable body")
            await self._validate_body(
                values["body"], changes.sample_context or current.sample_context
            )
        template = await self._repository.update(template_id, values)
        if changes.is_default:
            await self._repository.clear_default(template.kind, template.id)
        return _view(template)

    async def upload_docx(
        self, key: str, name: str, kind: TemplateKind, data: bytes, description: str
    ) -> TemplateView:
        if not data.startswith(b"PK"):
            raise ValidationAppError("DOCX template expected", code="file_content_mismatch")
        storage_key = new_storage_key("templates", "docx")
        await self._storage.put(storage_key, data)
        now = utcnow()
        template = await self._repository.insert(
            {
                "key": key,
                "name": name,
                "kind": kind.value,
                "engine": "docx",
                "description": description,
                "body": None,
                "storage_key": storage_key,
                "sample_context": {},
                "is_default": False,
                "active": True,
                "version": 1,
                "created_at": now,
                "updated_at": now,
            }
        )
        return _view(template)

    async def _source(self, template: TemplateDocument) -> TemplateSource:
        if template.engine == "docx":
            if not template.storage_key:
                raise NotFoundError("Template file missing")
            return TemplateSource("docx", docx_bytes=await self._storage.get(template.storage_key))
        return TemplateSource("html", body=template.body)

    async def _resolve(self, template_key: str | None, kind: TemplateKind) -> TemplateDocument:
        template = (
            await self._repository.find_by_key(template_key)
            if template_key
            else await self._repository.default_for(kind)
        )
        if template is None or template.kind != kind:
            raise NotFoundError(f"No active {kind.value} template found")
        return template

    async def render(
        self, template_key: str | None, kind: TemplateKind, fmt: str, context: dict[str, Any]
    ) -> bytes:
        template = await self._resolve(template_key, kind)
        try:
            return await self._toolkit.render(await self._source(template), fmt, context)
        except DocumentFormatError as exc:
            raise ValidationAppError(str(exc), code="render_failed") from exc

    async def preview(self, template_id: str, fmt: str) -> bytes:
        template = await self._repository.get(template_id)
        try:
            return await self._toolkit.render(
                await self._source(template), fmt, template.sample_context
            )
        except DocumentFormatError as exc:
            raise ValidationAppError(str(exc), code="render_failed") from exc

    async def _validate_body(self, body: str, sample: dict[str, Any]) -> None:
        try:
            await self._toolkit.render(TemplateSource("html", body=body), "html", sample)
        except DocumentFormatError as exc:
            raise ValidationAppError(str(exc), code="invalid_template") from exc
