"""Model Context Protocol endpoint (Streamable HTTP, stateless, JSON responses).

Clients such as Claude Code connect with
`claude mcp add --transport http nokri-seeker <url> --header "Authorization: Bearer nsk_..."`.
Every request carries a personal MCP key; tools run as that key's user and a read-only key
gets only the tools that change nothing.
"""

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse, Response

from app.core.container import provide
from app.core.entitlements import entitlements_for
from app.core.errors import AppError, AuthenticationError
from app.core.logging import get_logger
from app.core.rate_limit import rate_limit
from app.core.request_context import set_activity_source
from app.modules.assistant import tools as toolbox
from app.modules.assistant.service import AssistantService

logger = get_logger(__name__)

SUPPORTED_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
SERVER_INFO = {"name": "nokri-seeker", "version": "1.0.0"}
INSTRUCTIONS = (
    "Nokri Seeker job-search tools for the key's owner: applications tracker, documents, "
    "recruiter email from their own mailbox, job search, and Indeed auto-apply runs in their "
    "own browser. Show the user any email before calling send_email with confirm=true, and "
    "approve auto-apply items only with the user's agreement."
)

ServiceDep = Annotated[AssistantService, Depends(provide(AssistantService))]
mcp_router = APIRouter(tags=["mcp"])


def _bearer(request: Request) -> str:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AuthenticationError("Send an MCP key as 'Authorization: Bearer nsk_...'")
    return token.strip()


def _result(request_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


async def _dispatch(message: dict[str, Any], ctx: toolbox.ToolContext) -> dict[str, Any] | None:
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}
    if not isinstance(method, str):
        return _error(request_id, -32600, "Invalid request")
    if method.startswith("notifications/"):
        return None
    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
        return _result(
            request_id,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
                "instructions": INSTRUCTIONS,
            },
        )
    if method == "ping":
        return _result(request_id, {})
    if method == "tools/list":
        tools = toolbox.available(ctx.entitlements, ctx.can_write)
        return _result(request_id, {"tools": [t.mcp_definition() for t in tools]})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(args, dict):
            return _error(request_id, -32602, "tools/call needs a name and an arguments object")
        if name not in toolbox.BY_NAME:
            return _error(request_id, -32602, f"Unknown tool '{name}'")
        try:
            output = await toolbox.call(ctx, name, args)
            text = json.dumps(output, ensure_ascii=False, default=str)
            return _result(
                request_id, {"content": [{"type": "text", "text": text}], "isError": False}
            )
        except AppError as exc:
            return _result(
                request_id, {"content": [{"type": "text", "text": exc.message}], "isError": True}
            )
        except Exception as exc:
            logger.exception("mcp_tool_failed", tool=name)
            return _result(
                request_id,
                {"content": [{"type": "text", "text": f"Tool failed: {exc}"}], "isError": True},
            )
    return _error(request_id, -32601, f"Method not found: {method}")


@mcp_router.post("/mcp", dependencies=[Depends(rate_limit("RATE_LIMIT_MCP"))])
async def mcp_endpoint(request: Request, service: ServiceDep) -> Response:
    try:
        user_id, can_write = await service.authenticate(_bearer(request))
    except AuthenticationError as exc:
        return JSONResponse(
            _error(None, -32001, exc.message),
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": 'Bearer realm="nokri-seeker-mcp"'},
        )
    granted = await entitlements_for(request.app.state.container, user_id)
    if not granted.has("mcp"):
        return JSONResponse(
            _error(None, -32002, "MCP access is not included in your plan"),
            status_code=status.HTTP_403_FORBIDDEN,
        )
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(_error(None, -32700, "Parse error"), status_code=400)
    set_activity_source("mcp")
    ctx = toolbox.ToolContext(
        user_id=user_id, ports=service.ports, entitlements=granted, can_write=can_write
    )
    if isinstance(payload, list):
        replies = [
            r for r in [await _dispatch(m, ctx) for m in payload if isinstance(m, dict)] if r
        ]
        return JSONResponse(replies) if replies else Response(status_code=202)
    if not isinstance(payload, dict):
        return JSONResponse(_error(None, -32600, "Invalid request"), status_code=400)
    reply = await _dispatch(payload, ctx)
    return JSONResponse(reply) if reply else Response(status_code=202)


@mcp_router.get("/mcp")
async def mcp_no_stream() -> Response:
    """This server never pushes messages, so there is no event stream to open."""
    return Response(status_code=status.HTTP_405_METHOD_NOT_ALLOWED, headers={"Allow": "POST"})


@mcp_router.delete("/mcp")
async def mcp_no_session() -> Response:
    return Response(status_code=status.HTTP_405_METHOD_NOT_ALLOWED, headers={"Allow": "POST"})
