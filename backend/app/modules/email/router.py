from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel

from app.core.auth import CurrentPrincipal
from app.core.config import Settings
from app.core.container import provide
from app.core.entitlements import require_feature
from app.core.rate_limit import rate_limit
from app.modules.email.schemas import (
    AccountInput,
    AccountView,
    ConnectionCheck,
    DraftRequest,
    MessageInput,
    MessageUpdate,
    MessageView,
    Preset,
    ReplyCheckResult,
    SendRequest,
)
from app.modules.email.service import EmailService

router = APIRouter(
    prefix="/email", tags=["email"], dependencies=[Depends(require_feature("email"))]
)
ServiceDep = Annotated[EmailService, Depends(provide(EmailService))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]


class TestRequest(BaseModel):
    send_test_email: bool = False


@router.get("/presets", response_model=list[Preset])
async def presets(_: CurrentPrincipal, service: ServiceDep) -> list[Preset]:
    return service.presets()


@router.get("/account", response_model=AccountView | None)
async def get_account(principal: CurrentPrincipal, service: ServiceDep) -> AccountView | None:
    return await service.account(principal.user_id)


@router.put("/account", response_model=AccountView)
async def save_account(
    body: AccountInput, principal: CurrentPrincipal, service: ServiceDep
) -> AccountView:
    return await service.save_account(principal.user_id, body)


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(principal: CurrentPrincipal, service: ServiceDep) -> Response:
    await service.delete_account(principal.user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/account/test",
    response_model=ConnectionCheck,
    dependencies=[Depends(rate_limit("RATE_LIMIT_EMAIL_CHECK"))],
)
async def test_account(
    body: TestRequest, principal: CurrentPrincipal, service: ServiceDep
) -> ConnectionCheck:
    return await service.test_account(principal.user_id, body.send_test_email)


@router.get("/messages", response_model=list[MessageView])
async def list_messages(
    principal: CurrentPrincipal,
    service: ServiceDep,
    settings: SettingsDep,
    application_id: Annotated[str | None, Query()] = None,
) -> list[MessageView]:
    return await service.list_messages(
        principal.user_id, application_id, settings.PAGINATION_MAX_PAGE_SIZE
    )


@router.post("/messages", response_model=MessageView, status_code=status.HTTP_201_CREATED)
async def create_message(
    body: MessageInput, principal: CurrentPrincipal, service: ServiceDep
) -> MessageView:
    return await service.create(principal.user_id, body)


@router.post(
    "/messages/draft",
    response_model=MessageView,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("RATE_LIMIT_AI"))],
)
async def draft_message(
    body: DraftRequest, principal: CurrentPrincipal, service: ServiceDep
) -> MessageView:
    return await service.draft(principal.user_id, body)


@router.get("/messages/{message_id}", response_model=MessageView)
async def get_message(
    message_id: str, principal: CurrentPrincipal, service: ServiceDep
) -> MessageView:
    return await service.get(principal.user_id, message_id)


@router.patch("/messages/{message_id}", response_model=MessageView)
async def update_message(
    message_id: str, body: MessageUpdate, principal: CurrentPrincipal, service: ServiceDep
) -> MessageView:
    return await service.update(principal.user_id, message_id, body)


@router.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_message(
    message_id: str, principal: CurrentPrincipal, service: ServiceDep
) -> Response:
    await service.delete(principal.user_id, message_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/messages/{message_id}/send",
    response_model=MessageView,
    dependencies=[Depends(rate_limit("RATE_LIMIT_EMAIL_SEND"))],
)
async def send_message(
    message_id: str, body: SendRequest, principal: CurrentPrincipal, service: ServiceDep
) -> MessageView:
    return await service.send(principal.user_id, message_id, body.confirm)


@router.post(
    "/replies/check",
    response_model=ReplyCheckResult,
    dependencies=[Depends(rate_limit("RATE_LIMIT_EMAIL_CHECK"))],
)
async def check_replies(
    principal: CurrentPrincipal,
    service: ServiceDep,
    application_id: Annotated[str | None, Query()] = None,
) -> ReplyCheckResult:
    return await service.check_replies(principal.user_id, application_id)
