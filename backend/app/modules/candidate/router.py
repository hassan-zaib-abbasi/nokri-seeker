from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from app.core.auth import CurrentPrincipal
from app.core.container import provide
from app.core.errors import NotFoundError
from app.core.rate_limit import rate_limit
from app.modules.candidate.profile_schema import Preferences, ProfileContent
from app.modules.candidate.public import PreferencesVersion, ProfileVersion
from app.modules.candidate.service import (
    CandidateService,
    Completeness,
    ProfileDraft,
    VersionSummary,
)

router = APIRouter(prefix="/candidate", tags=["candidate"])

ServiceDep = Annotated[CandidateService, Depends(provide(CandidateService))]


class ExtractRequest(BaseModel):
    document_id: str | None = None


class SaveProfileRequest(BaseModel):
    content: ProfileContent
    source_document_id: str | None = None


@router.post(
    "/profile/extract",
    response_model=ProfileDraft,
    dependencies=[Depends(rate_limit("RATE_LIMIT_AI_EXTRACT"))],
)
async def extract_profile(
    body: ExtractRequest, principal: CurrentPrincipal, candidate: ServiceDep
) -> ProfileDraft:
    return await candidate.extract(principal.user_id, body.document_id)


@router.get("/profile/draft", response_model=ProfileDraft | None)
async def get_draft(principal: CurrentPrincipal, candidate: ServiceDep) -> ProfileDraft | None:
    return await candidate.draft(principal.user_id)


@router.delete("/profile/draft", status_code=status.HTTP_204_NO_CONTENT)
async def discard_draft(principal: CurrentPrincipal, candidate: ServiceDep) -> Response:
    await candidate.discard_draft(principal.user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/profile", response_model=ProfileVersion | None)
async def get_profile(principal: CurrentPrincipal, candidate: ServiceDep) -> ProfileVersion | None:
    return await candidate.current(principal.user_id)


@router.put("/profile", response_model=ProfileVersion)
async def save_profile(
    body: SaveProfileRequest, principal: CurrentPrincipal, candidate: ServiceDep
) -> ProfileVersion:
    return await candidate.save(principal.user_id, body.content, body.source_document_id)


@router.get("/profile/versions", response_model=list[VersionSummary])
async def profile_versions(
    principal: CurrentPrincipal, candidate: ServiceDep
) -> list[VersionSummary]:
    return await candidate.versions(principal.user_id)


@router.get("/profile/versions/{version}", response_model=ProfileVersion)
async def profile_version(
    version: int, principal: CurrentPrincipal, candidate: ServiceDep
) -> ProfileVersion:
    return await candidate.get_version(principal.user_id, version)


@router.post("/profile/versions/{version}/restore", response_model=ProfileVersion)
async def restore_profile(
    version: int, principal: CurrentPrincipal, candidate: ServiceDep
) -> ProfileVersion:
    return await candidate.restore(principal.user_id, version)


@router.get("/preferences", response_model=PreferencesVersion | None)
async def get_preferences(
    principal: CurrentPrincipal, candidate: ServiceDep
) -> PreferencesVersion | None:
    return await candidate.current_preferences(principal.user_id)


@router.put("/preferences", response_model=PreferencesVersion)
async def save_preferences(
    body: Preferences, principal: CurrentPrincipal, candidate: ServiceDep
) -> PreferencesVersion:
    return await candidate.save_preferences(principal.user_id, body)


@router.get("/completeness", response_model=Completeness)
async def completeness(principal: CurrentPrincipal, candidate: ServiceDep) -> Completeness:
    return await candidate.completeness_detail(principal.user_id)


@router.get("/context-preview")
async def context_preview(principal: CurrentPrincipal, candidate: ServiceDep) -> dict[str, object]:
    """What the AI features see about you; useful for transparency."""
    context = await candidate.context(principal.user_id)
    if context is None:
        raise NotFoundError("No profile yet", code="no_profile")
    return {
        "profile_version": context.profile_version,
        "preferences_version": context.preferences_version,
        "ai_text_chars": len(context.ai_text),
    }
