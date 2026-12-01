from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status

from app.core.auth import require_permissions
from app.core.config import Settings
from app.core.container import provide
from app.modules.documents.http import file_response, read_limited
from app.modules.documents.permissions import TEMPLATES_MANAGE
from app.modules.documents.public import TemplateKind, TemplateView
from app.modules.documents.templates_service import (
    TemplateChanges,
    TemplateDetail,
    TemplateInput,
    TemplatesService,
)
from app.modules.documents.validation import MIME_TYPES

admin_router = APIRouter(
    prefix="/document-templates",
    tags=["admin: document templates"],
    dependencies=[Depends(require_permissions(TEMPLATES_MANAGE))],
)

TemplatesDep = Annotated[TemplatesService, Depends(provide(TemplatesService))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]


@admin_router.get("", response_model=list[TemplateView])
async def list_templates(
    templates: TemplatesDep, kind: Annotated[TemplateKind | None, Query()] = None
) -> list[TemplateView]:
    return await templates.list_templates(kind, active_only=False)


@admin_router.get("/{template_id}", response_model=TemplateDetail)
async def get_template(template_id: str, templates: TemplatesDep) -> TemplateDetail:
    return await templates.detail(template_id)


@admin_router.post("", response_model=TemplateView, status_code=status.HTTP_201_CREATED)
async def create_template(body: TemplateInput, templates: TemplatesDep) -> TemplateView:
    return await templates.create(body)


@admin_router.patch("/{template_id}", response_model=TemplateView)
async def update_template(
    template_id: str, body: TemplateChanges, templates: TemplatesDep
) -> TemplateView:
    return await templates.update(template_id, body)


@admin_router.post("/docx", response_model=TemplateView, status_code=status.HTTP_201_CREATED)
async def upload_docx_template(
    templates: TemplatesDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
    key: Annotated[str, Form(pattern=r"^[a-z0-9_]{3,60}$")],
    name: Annotated[str, Form(min_length=1, max_length=120)],
    kind: Annotated[TemplateKind, Form()],
    description: Annotated[str, Form(max_length=500)] = "",
) -> TemplateView:
    data = await read_limited(file, int(settings.UPLOAD_MAX_SIZE_MB * 1024 * 1024))
    return await templates.upload_docx(key, name, kind, data, description)


@admin_router.get("/{template_id}/preview")
async def preview_template(
    template_id: str,
    templates: TemplatesDep,
    fmt: Annotated[Literal["pdf", "html", "docx"], Query(alias="format")] = "pdf",
) -> Response:
    data = await templates.preview(template_id, fmt)
    return file_response(data, f"preview.{fmt}", MIME_TYPES[fmt], inline=fmt != "docx")
