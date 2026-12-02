from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.auth import CurrentPrincipal
from app.core.config import Settings
from app.core.container import provide
from app.core.entitlements import require_feature
from app.core.rate_limit import rate_limit
from app.modules.assistant import tools as toolbox
from app.modules.assistant.service import (
    AssistantService,
    CreatedKey,
    KeyInput,
    KeyView,
    MessageInput,
    PrefsInput,
    PrefsView,
    ThreadSummary,
    ThreadView,
)

ServiceDep = Annotated[AssistantService, Depends(provide(AssistantService))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]

chat_router = APIRouter(
    prefix="/assistant", tags=["assistant"], dependencies=[Depends(require_feature("assistant"))]
)
keys_router = APIRouter(prefix="/mcp", tags=["mcp"], dependencies=[Depends(require_feature("mcp"))])


# -- per-user AI settings --------------------------------------------------------------------


@chat_router.get("/settings", response_model=PrefsView)
async def get_prefs(principal: CurrentPrincipal, service: ServiceDep) -> PrefsView:
    return await service.prefs(principal.user_id)


@chat_router.put("/settings", response_model=PrefsView)
async def put_prefs(
    body: PrefsInput, principal: CurrentPrincipal, service: ServiceDep
) -> PrefsView:
    return await service.update_prefs(principal.user_id, body)


# -- chat ------------------------------------------------------------------------------------


@chat_router.get("/threads", response_model=list[ThreadSummary])
async def list_threads(principal: CurrentPrincipal, service: ServiceDep) -> list[ThreadSummary]:
    return await service.threads(principal.user_id)


@chat_router.post("/threads", response_model=ThreadView, status_code=status.HTTP_201_CREATED)
async def create_thread(principal: CurrentPrincipal, service: ServiceDep) -> ThreadView:
    return await service.create_thread(principal.user_id)


@chat_router.get("/threads/{thread_id}", response_model=ThreadView)
async def get_thread(
    thread_id: str, principal: CurrentPrincipal, service: ServiceDep
) -> ThreadView:
    return await service.thread(principal.user_id, thread_id)


@chat_router.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_thread(
    thread_id: str, principal: CurrentPrincipal, service: ServiceDep
) -> Response:
    await service.delete_thread(principal.user_id, thread_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@chat_router.post(
    "/threads/{thread_id}/messages",
    response_model=ThreadView,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("RATE_LIMIT_ASSISTANT"))],
)
async def post_message(
    thread_id: str, body: MessageInput, principal: CurrentPrincipal, service: ServiceDep
) -> ThreadView:
    return await service.post(principal.user_id, thread_id, body)


# -- MCP keys and info -----------------------------------------------------------------------


@keys_router.get("/info")
async def mcp_info(
    request: Request, principal: CurrentPrincipal, service: ServiceDep, settings: SettingsDep
) -> dict[str, object]:
    ctx = await service.context(principal.user_id, can_write=True)
    base = str(request.base_url).rstrip("/")
    return {
        "endpoint": f"{base}{settings.API_PREFIX}/mcp",
        "server_name": "nokri-seeker",
        "tools": [
            {
                "name": t.name,
                "description": t.description,
                "write": t.write,
                "destructive": t.destructive,
                "feature": t.feature,
                "available": t in toolbox.available(ctx.entitlements, True),
            }
            for t in toolbox.TOOLS
        ],
    }


@keys_router.get("/keys", response_model=list[KeyView])
async def list_keys(principal: CurrentPrincipal, service: ServiceDep) -> list[KeyView]:
    return await service.keys(principal.user_id)


@keys_router.post("/keys", response_model=CreatedKey, status_code=status.HTTP_201_CREATED)
async def create_key(
    body: KeyInput, principal: CurrentPrincipal, service: ServiceDep
) -> CreatedKey:
    return await service.create_key(principal.user_id, body)


@keys_router.delete("/keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_key(key_id: str, principal: CurrentPrincipal, service: ServiceDep) -> Response:
    await service.revoke_key(principal.user_id, key_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
