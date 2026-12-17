from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field

from app.core.auth import CurrentPrincipal
from app.core.container import provide
from app.core.entitlements import require_feature
from app.core.pagination import Page, PageParamsDep
from app.modules.applications.public import (
    ApplicationStatus,
    ApplicationView,
    ReminderInput,
    ReminderStatus,
    ReminderView,
)
from app.modules.applications.service import (
    ApplicationsService,
    CreateApplication,
    UpdateApplication,
)
from app.modules.users.public import UsersPort

router = APIRouter(tags=["applications"], dependencies=[Depends(require_feature("applications"))])
ServiceDep = Annotated[ApplicationsService, Depends(provide(ApplicationsService))]
UsersDep = Annotated[UsersPort, Depends(provide(UsersPort))]
MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class StatusChange(BaseModel):
    status: ApplicationStatus
    note: str | None = Field(default=None, max_length=4000)
    at: datetime | None = None


class NoteInput(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ReminderUpdate(BaseModel):
    status: ReminderStatus | None = None
    due_at: datetime | None = None


@router.post("/applications", response_model=ApplicationView, status_code=status.HTTP_201_CREATED)
async def create_application(
    body: CreateApplication, principal: CurrentPrincipal, service: ServiceDep
) -> ApplicationView:
    return await service.create(principal.user_id, body)


@router.get("/applications", response_model=Page[ApplicationView])
async def list_applications(
    principal: CurrentPrincipal,
    service: ServiceDep,
    params: PageParamsDep,
    statuses: Annotated[list[ApplicationStatus] | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
    platforms: Annotated[list[str] | None, Query(alias="platform", max_length=20)] = None,
    applied_from: Annotated[date | None, Query()] = None,
    applied_to: Annotated[date | None, Query()] = None,
) -> Page[ApplicationView]:
    return await service.search(
        principal.user_id, statuses or [], search, params, platforms, (applied_from, applied_to)
    )


@router.get("/applications/board", response_model=dict[str, list[ApplicationView]])
async def board(
    principal: CurrentPrincipal,
    service: ServiceDep,
    search: Annotated[str | None, Query(max_length=200)] = None,
    platforms: Annotated[list[str] | None, Query(alias="platform", max_length=20)] = None,
    applied_from: Annotated[date | None, Query()] = None,
    applied_to: Annotated[date | None, Query()] = None,
) -> dict[str, list[ApplicationView]]:
    return await service.board(principal.user_id, search, platforms, (applied_from, applied_to))


@router.get("/applications/platforms", response_model=dict[str, int])
async def platform_counts(principal: CurrentPrincipal, service: ServiceDep) -> dict[str, int]:
    """How many applications the user has on each platform (for the filter labels)."""
    return await service.platforms(principal.user_id)


@router.get("/applications/export")
async def export_applications(
    principal: CurrentPrincipal,
    service: ServiceDep,
    users: UsersDep,
    fmt: Annotated[Literal["pdf", "docx"], Query(alias="format")] = "pdf",
    statuses: Annotated[list[ApplicationStatus] | None, Query(alias="status")] = None,
) -> Response:
    user = await users.get(principal.user_id)
    data = await service.export(principal.user_id, user.full_name, fmt, statuses or [])
    return Response(
        data,
        media_type=MIME[fmt],
        headers={"Content-Disposition": f'attachment; filename="applications.{fmt}"'},
    )


@router.get("/applications/{application_id}", response_model=ApplicationView)
async def get_application(
    application_id: str, principal: CurrentPrincipal, service: ServiceDep
) -> ApplicationView:
    return await service.get(principal.user_id, application_id)


@router.patch("/applications/{application_id}", response_model=ApplicationView)
async def update_application(
    application_id: str, body: UpdateApplication, principal: CurrentPrincipal, service: ServiceDep
) -> ApplicationView:
    return await service.update(principal.user_id, application_id, body)


@router.post("/applications/{application_id}/status", response_model=ApplicationView)
async def change_status(
    application_id: str, body: StatusChange, principal: CurrentPrincipal, service: ServiceDep
) -> ApplicationView:
    return await service.set_status(
        principal.user_id, application_id, body.status, body.note, body.at
    )


@router.post("/applications/{application_id}/notes", response_model=ApplicationView)
async def add_note(
    application_id: str, body: NoteInput, principal: CurrentPrincipal, service: ServiceDep
) -> ApplicationView:
    return await service.add_note(principal.user_id, application_id, body.text)


@router.delete("/applications/{application_id}/notes/{note_id}", response_model=ApplicationView)
async def delete_note(
    application_id: str, note_id: str, principal: CurrentPrincipal, service: ServiceDep
) -> ApplicationView:
    return await service.delete_note(principal.user_id, application_id, note_id)


@router.delete("/applications/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    application_id: str, principal: CurrentPrincipal, service: ServiceDep
) -> Response:
    await service.delete(principal.user_id, application_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/applications/{application_id}/reminders", response_model=ReminderView, status_code=201
)
async def add_reminder(
    application_id: str, body: ReminderInput, principal: CurrentPrincipal, service: ServiceDep
) -> ReminderView:
    return await service.add_reminder(principal.user_id, application_id, body)


@router.get("/reminders", response_model=list[ReminderView])
async def list_reminders(
    principal: CurrentPrincipal,
    service: ServiceDep,
    reminder_status: Annotated[ReminderStatus | None, Query(alias="status")] = None,
    application_id: Annotated[str | None, Query()] = None,
) -> list[ReminderView]:
    return await service.reminders(principal.user_id, reminder_status, application_id)


@router.post("/reminders", response_model=ReminderView, status_code=201)
async def add_standalone_reminder(
    body: ReminderInput, principal: CurrentPrincipal, service: ServiceDep
) -> ReminderView:
    return await service.add_reminder(principal.user_id, None, body)


@router.patch("/reminders/{reminder_id}", response_model=ReminderView)
async def update_reminder(
    reminder_id: str, body: ReminderUpdate, principal: CurrentPrincipal, service: ServiceDep
) -> ReminderView:
    return await service.update_reminder(principal.user_id, reminder_id, body.status, body.due_at)
