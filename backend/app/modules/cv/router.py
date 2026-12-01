from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel

from app.core.auth import CurrentPrincipal
from app.core.config import Settings
from app.core.container import provide
from app.core.entitlements import require_feature
from app.core.rate_limit import rate_limit
from app.modules.cv.schemas import ATSReport, ATSSuggestionsOutput, CVContent, DraftKind, DraftView
from app.modules.cv.service import (
    ATSRequest,
    BuildRequest,
    CVService,
    GenerateRequest,
    RefineRequest,
    SaveDraft,
)
from app.modules.documents.public import DocumentView, TemplateView

router = APIRouter(prefix="/cv", tags=["cv"], dependencies=[Depends(require_feature("cv_studio"))])
ServiceDep = Annotated[CVService, Depends(provide(CVService))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]
AI_LIMIT = [Depends(rate_limit("RATE_LIMIT_AI"))]


class PreviewRequest(BaseModel):
    kind: DraftKind = DraftKind.CV
    template_key: str | None = None
    content: dict[str, Any] | None = None


class DraftUpdate(BaseModel):
    content: dict[str, Any]


class SavedDraft(BaseModel):
    draft: DraftView
    document: DocumentView


@router.get("/templates", response_model=list[TemplateView])
async def templates(_: CurrentPrincipal, service: ServiceDep) -> list[TemplateView]:
    return await service.templates()


@router.get("/base", response_model=CVContent)
async def base(principal: CurrentPrincipal, service: ServiceDep) -> CVContent:
    return await service.base(principal.user_id)


@router.post("/preview")
async def preview(
    body: PreviewRequest, principal: CurrentPrincipal, service: ServiceDep
) -> Response:
    data = await service.preview(principal.user_id, body.kind, body.template_key, body.content)
    return Response(data, media_type="application/pdf")


@router.post("/build", response_model=DocumentView, status_code=status.HTTP_201_CREATED)
async def build(
    body: BuildRequest, principal: CurrentPrincipal, service: ServiceDep
) -> DocumentView:
    return await service.build(principal.user_id, body)


@router.post("/ats", response_model=ATSReport)
async def ats(body: ATSRequest, principal: CurrentPrincipal, service: ServiceDep) -> ATSReport:
    return await service.ats(principal.user_id, body)


@router.post("/ats/suggestions", response_model=ATSSuggestionsOutput, dependencies=AI_LIMIT)
async def ats_suggestions(
    body: ATSRequest, principal: CurrentPrincipal, service: ServiceDep
) -> ATSSuggestionsOutput:
    return await service.ats_suggestions(principal.user_id, body)


@router.post(
    "/tailor", response_model=DraftView, status_code=status.HTTP_201_CREATED, dependencies=AI_LIMIT
)
async def tailor(
    body: GenerateRequest, principal: CurrentPrincipal, service: ServiceDep
) -> DraftView:
    return await service.tailor(principal.user_id, body)


@router.post(
    "/cover-letter",
    response_model=DraftView,
    status_code=status.HTTP_201_CREATED,
    dependencies=AI_LIMIT,
)
async def cover_letter(
    body: GenerateRequest, principal: CurrentPrincipal, service: ServiceDep
) -> DraftView:
    return await service.cover_letter(principal.user_id, body)


@router.get("/drafts", response_model=list[DraftView])
async def list_drafts(
    principal: CurrentPrincipal,
    service: ServiceDep,
    settings: SettingsDep,
    kind: Annotated[DraftKind | None, Query()] = None,
    application_id: Annotated[str | None, Query()] = None,
) -> list[DraftView]:
    return await service.list_drafts(
        principal.user_id, kind, application_id, settings.PAGINATION_MAX_PAGE_SIZE
    )


@router.get("/drafts/{draft_id}", response_model=DraftView)
async def get_draft(draft_id: str, principal: CurrentPrincipal, service: ServiceDep) -> DraftView:
    return await service.get(principal.user_id, draft_id)


@router.patch("/drafts/{draft_id}", response_model=DraftView)
async def update_draft(
    draft_id: str, body: DraftUpdate, principal: CurrentPrincipal, service: ServiceDep
) -> DraftView:
    return await service.update(principal.user_id, draft_id, body.content)


@router.delete("/drafts/{draft_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_draft(draft_id: str, principal: CurrentPrincipal, service: ServiceDep) -> Response:
    await service.delete(principal.user_id, draft_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/drafts/{draft_id}/refine",
    response_model=DraftView,
    status_code=status.HTTP_201_CREATED,
    dependencies=AI_LIMIT,
)
async def refine_draft(
    draft_id: str, body: RefineRequest, principal: CurrentPrincipal, service: ServiceDep
) -> DraftView:
    return await service.refine(principal.user_id, draft_id, body)


@router.post("/drafts/{draft_id}/save", response_model=SavedDraft)
async def save_draft(
    draft_id: str, body: SaveDraft, principal: CurrentPrincipal, service: ServiceDep
) -> SavedDraft:
    draft, document = await service.save(principal.user_id, draft_id, body)
    return SavedDraft(draft=draft, document=document)
