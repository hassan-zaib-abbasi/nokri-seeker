import asyncio
import json
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.entitlements import Entitlements
from app.core.errors import AppError, AuthenticationError, ConflictError
from app.core.logging import get_logger
from app.core.request_context import set_activity_source
from app.core.security.tokens import generate_opaque_token, hash_opaque_token
from app.modules.ai.public import AIPort
from app.modules.assistant import tools as toolbox
from app.modules.assistant.repository import (
    AssistantPrefs,
    KeysRepository,
    McpKey,
    PrefsRepository,
    Thread,
    ThreadsRepository,
)
from app.modules.audit.public import AuditRecord
from app.modules.users.public import UsersPort, UserStatus

logger = get_logger(__name__)

KEY_PREFIX = "nsk_"
AI_FEATURE = "assistant"
Scope = Literal["read", "write"]
EntitlementsFn = Callable[[str], Awaitable[Entitlements]]

SYSTEM_PROMPT = """You are the Nokri Seeker assistant. You work for one job seeker inside their \
job-search app and act through the tools you are given: their tracked applications, documents \
(CVs), recruiter email from their own mailbox, the app's job search, and Indeed auto-apply runs \
that execute in their own logged-in Chrome.

How to work:
- Do the work with the tools rather than describing how the user could do it. Look things up \
before you ask the user for something a tool can tell you (rules, CV ids, applications).
- Keep the user's records accurate. When a job is applied to outside auto-apply (email, a \
company site), record it with add_application. Never invent applications, replies or results.
- Auto-apply: start runs with start_auto_apply, then check them with get_auto_apply_run. Rules \
in approve-first mode stop at "awaiting_approval": show the user the jobs found (title, company, \
salary, reason) and approve only the ones they choose. If a run stops because Indeed asks for a \
login or a verification check, tell the user plainly; never try to get around it.
- Email: draft first and show the user the recipient, subject, body and attachments. Call \
send_email with confirm=true only after the user has approved that exact email in this chat.
- Applications and emails must reflect the user's real experience; do not add skills, years or \
achievements they have not stated.
- Be brief. Report what you did and what needs the user's decision. Use short lists and plain \
links."""


ModelTier = Literal["writing", "bulk"]
Effort = Literal["low", "medium", "high"]


class PrefsInput(BaseModel):
    instructions: str = Field(default="", max_length=6000)
    model_tier: ModelTier = "writing"
    effort: Effort | None = None


class PrefsView(PrefsInput):
    model: str
    default_effort: str | None
    base_prompt: str
    updated_at: datetime | None


class KeyInput(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    scope: Scope = "write"


class KeyView(BaseModel):
    id: str
    name: str
    prefix: str
    scope: Scope
    created_at: datetime
    last_used_at: datetime | None
    revoked: bool


class CreatedKey(BaseModel):
    key: KeyView
    token: str = Field(description="Shown once; only a hash is stored")


class ThreadSummary(BaseModel):
    id: str
    title: str
    status: str
    updated_at: datetime


class ThreadView(ThreadSummary):
    events: list[dict[str, Any]]
    error: str | None
    cost_usd: float
    created_at: datetime


class MessageInput(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


def _key_view(key: McpKey) -> KeyView:
    return KeyView(
        id=key.id,
        name=key.name,
        prefix=key.prefix,
        scope="read" if key.scope == "read" else "write",
        created_at=key.created_at,
        last_used_at=key.last_used_at,
        revoked=key.revoked_at is not None,
    )


def _thread_view(thread: Thread) -> ThreadView:
    return ThreadView(
        id=thread.id,
        title=thread.title,
        status=thread.status,
        updated_at=thread.updated_at,
        events=thread.events,
        error=thread.error,
        cost_usd=round(thread.cost_usd, 4),
        created_at=thread.created_at,
    )


def _event(kind: str, **fields: Any) -> dict[str, Any]:
    return {"at": utcnow(), "kind": kind, **fields}


def _short(value: Any, limit: int = 400) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[:limit] + "…"


class AssistantService:
    def __init__(
        self,
        keys: KeysRepository,
        threads: ThreadsRepository,
        prefs: PrefsRepository,
        ports: toolbox.Ports,
        ai: AIPort,
        users: UsersPort,
        entitlements: EntitlementsFn,
        settings: Settings,
    ) -> None:
        self._keys = keys
        self._threads = threads
        self._prefs = prefs
        self._ports = ports
        self._ai = ai
        self._users = users
        self._entitlements = entitlements
        self._settings = settings
        self._tasks: dict[str, asyncio.Task[None]] = {}

    # -- tool context ----------------------------------------------------------------------

    @property
    def ports(self) -> toolbox.Ports:
        return self._ports

    async def context(self, user_id: str, can_write: bool) -> toolbox.ToolContext:
        return toolbox.ToolContext(
            user_id=user_id,
            ports=self._ports,
            entitlements=await self._entitlements(user_id),
            can_write=can_write,
        )

    # -- per-user AI settings ------------------------------------------------------------

    def _tier_model(self, tier: str) -> str:
        return self._settings.AI_MODEL_BULK if tier == "bulk" else self._settings.AI_MODEL_WRITING

    def _prefs_view(self, prefs: AssistantPrefs | None) -> PrefsView:
        tier: ModelTier = "bulk" if prefs and prefs.model_tier == "bulk" else "writing"
        effort = prefs.effort if prefs and prefs.effort in ("low", "medium", "high") else None
        return PrefsView(
            instructions=prefs.instructions if prefs else "",
            model_tier=tier,
            effort=effort,
            model=self._tier_model(tier),
            default_effort="medium",
            base_prompt=SYSTEM_PROMPT,
            updated_at=prefs.updated_at if prefs else None,
        )

    async def prefs(self, user_id: str) -> PrefsView:
        return self._prefs_view(await self._prefs.for_user(user_id))

    async def update_prefs(self, user_id: str, data: PrefsInput) -> PrefsView:
        view = self._prefs_view(
            await self._prefs.upsert(user_id, {**data.model_dump(), "user_id": user_id})
        )
        await self._log(
            user_id,
            "settings.ai_updated",
            "assistant_settings",
            None,
            {
                "model_tier": data.model_tier,
                "effort": data.effort,
                "instructions_chars": len(data.instructions),
            },
        )
        return view

    async def _log(
        self,
        user_id: str,
        action: str,
        target_type: str,
        target_id: str | None,
        changes: dict[str, Any],
    ) -> None:
        await self._ports.audit.record_quietly(
            AuditRecord(
                actor_id=user_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                changes=changes,
            )
        )

    def _system_prompt(self, prefs: AssistantPrefs | None) -> str:
        parts = [SYSTEM_PROMPT, f"Today's date: {utcnow():%Y-%m-%d}."]
        if prefs and prefs.instructions.strip():
            parts.append(
                "The user's own instructions for you follow. Apply them, except where they "
                "conflict with the rules above (confirming emails before sending, never "
                "inventing experience or records, never getting around a site's checks):\n"
                f"<user_instructions>\n{prefs.instructions.strip()}\n</user_instructions>"
            )
        return "\n\n".join(parts)

    # -- MCP keys --------------------------------------------------------------------------

    async def keys(self, user_id: str) -> list[KeyView]:
        return [_key_view(k) for k in await self._keys.for_user(user_id)]

    async def create_key(self, user_id: str, data: KeyInput) -> CreatedKey:
        token = KEY_PREFIX + generate_opaque_token(32)
        key = await self._keys.insert_owned(
            user_id,
            {
                "name": data.name,
                "prefix": token[: len(KEY_PREFIX) + 6],
                "token_hash": hash_opaque_token(token),
                "scope": data.scope,
                "created_at": utcnow(),
                "last_used_at": None,
                "revoked_at": None,
            },
        )
        await self._log(
            user_id,
            "access.key_created",
            "mcp_key",
            key.id,
            {"name": data.name, "scope": data.scope, "prefix": key.prefix},
        )
        return CreatedKey(key=_key_view(key), token=token)

    async def revoke_key(self, user_id: str, key_id: str) -> None:
        key = await self._keys.update_owned(user_id, key_id, {"revoked_at": utcnow()})
        await self._log(
            user_id,
            "access.key_revoked",
            "mcp_key",
            key_id,
            {"name": key.name, "prefix": key.prefix},
        )

    async def authenticate(self, token: str) -> tuple[str, bool]:
        """Return (user_id, can_write) for a valid, unrevoked key of an active user."""
        if not token.startswith(KEY_PREFIX):
            raise AuthenticationError("Invalid MCP key", code="invalid_mcp_key")
        key = await self._keys.by_hash(hash_opaque_token(token))
        if key is None:
            raise AuthenticationError("Invalid or revoked MCP key", code="invalid_mcp_key")
        identity = await self._users.get_identity(key.user_id)
        if identity.status is not UserStatus.ACTIVE:
            raise AuthenticationError("This account is disabled", code="account_disabled")
        await self._keys.touch(key.id)
        return key.user_id, key.scope == "write"

    # -- chat ------------------------------------------------------------------------------

    async def threads(self, user_id: str) -> list[ThreadSummary]:
        return [
            ThreadSummary(id=t.id, title=t.title, status=t.status, updated_at=t.updated_at)
            for t in await self._threads.recent(user_id, 50)
        ]

    async def thread(self, user_id: str, thread_id: str) -> ThreadView:
        return _thread_view(await self._threads.get_owned(user_id, thread_id))

    async def create_thread(self, user_id: str) -> ThreadView:
        now = utcnow()
        thread = await self._threads.insert_owned(
            user_id,
            {
                "title": "New conversation",
                "status": "idle",
                "messages": [],
                "events": [],
                "error": None,
                "cost_usd": 0.0,
                "created_at": now,
                "updated_at": now,
            },
        )
        return _thread_view(thread)

    async def delete_thread(self, user_id: str, thread_id: str) -> None:
        task = self._tasks.pop(thread_id, None)
        if task:
            task.cancel()
        await self._threads.delete_owned(user_id, thread_id)

    async def post(self, user_id: str, thread_id: str, data: MessageInput) -> ThreadView:
        thread = await self._threads.claim(user_id, thread_id)
        if thread is None:
            raise ConflictError("The assistant is still working on your last message")
        changes: dict[str, Any] = {}
        if not thread.messages:
            changes["title"] = data.text.strip().splitlines()[0][:70]
        await self._threads.append(
            thread_id,
            messages=[{"role": "user", "content": data.text}],
            events=[_event("user", text=data.text)],
            changes=changes,
        )
        task = asyncio.create_task(self.run(user_id, thread_id))
        self._tasks[thread_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(thread_id, None))
        return _thread_view(await self._threads.get_owned(user_id, thread_id))

    async def run(self, user_id: str, thread_id: str) -> None:
        """The agent loop: one model turn, run the tools it asked for, repeat until it is done."""
        set_activity_source("assistant")
        try:
            ctx = await self.context(user_id, can_write=True)
            tools = [t.definition() for t in toolbox.available(ctx.entitlements, True)]
            prefs = await self._prefs.for_user(user_id)
            system = self._system_prompt(prefs)
            model = self._tier_model(prefs.model_tier) if prefs else None
            effort = prefs.effort if prefs else None
            for _ in range(self._settings.ASSISTANT_MAX_STEPS):
                thread = await self._threads.get_any(thread_id)
                turn = await self._ai.converse(
                    feature=AI_FEATURE,
                    user_id=user_id,
                    system=system,
                    messages=thread.messages,
                    tools=tools,
                    model=model,
                    effort=effort,
                )
                events = [
                    _event("assistant", text=b["text"])
                    for b in turn.content
                    if b.get("type") == "text" and b.get("text", "").strip()
                ]
                await self._threads.append(
                    thread_id,
                    messages=[{"role": "assistant", "content": turn.content}],
                    events=events,
                    cost=turn.cost_usd,
                )
                if turn.stop_reason == "pause_turn":
                    continue
                if turn.stop_reason != "tool_use":
                    if turn.stop_reason == "max_tokens":
                        await self._threads.append(
                            thread_id,
                            events=[_event("error", text="The answer was cut off (length limit).")],
                        )
                    break
                results, tool_events = await self._run_tools(ctx, turn.content)
                await self._threads.append(
                    thread_id,
                    messages=[{"role": "user", "content": results}],
                    events=tool_events,
                )
            else:
                await self._threads.append(
                    thread_id,
                    events=[_event("error", text="Stopped after the step limit; ask me to go on.")],
                )
            await self._threads.append(thread_id, changes={"status": "idle"})
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # the conversation must always leave the working state
            logger.exception("assistant_run_failed", thread_id=thread_id)
            message = exc.message if isinstance(exc, AppError) else f"{type(exc).__name__}: {exc}"
            await self._threads.append(
                thread_id,
                events=[_event("error", text=message)],
                changes={"status": "error", "error": message},
            )

    async def _run_tools(
        self, ctx: toolbox.ToolContext, content: list[dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        results: list[dict[str, Any]] = []
        events: list[dict[str, Any]] = []
        limit = self._settings.ASSISTANT_TOOL_RESULT_MAX_CHARS
        for block in content:
            if block.get("type") != "tool_use":
                continue
            name, args = block["name"], block.get("input") or {}
            events.append(_event("tool_call", tool=name, text=_short(args, 300)))
            try:
                output = await toolbox.call(ctx, name, args)
                text = json.dumps(output, ensure_ascii=False, default=str)
                if len(text) > limit:
                    text = text[:limit] + "\n[truncated]"
                results.append({"type": "tool_result", "tool_use_id": block["id"], "content": text})
                events.append(_event("tool_result", tool=name, text=_short(output)))
            except Exception as exc:  # report every failure back to the model
                message = (
                    exc.message if isinstance(exc, AppError) else f"{type(exc).__name__}: {exc}"
                )
                if not isinstance(exc, AppError):
                    logger.exception("assistant_tool_failed", tool=name)
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block["id"],
                        "content": message,
                        "is_error": True,
                    }
                )
                events.append(_event("tool_error", tool=name, text=message))
        return results, events

    async def reset_stuck(self) -> None:
        await self._threads.reset_stuck()
