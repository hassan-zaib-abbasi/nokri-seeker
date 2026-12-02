"""One tool catalogue for the in-app chat agent and the MCP endpoint.

Each tool names the plan feature it needs and whether it changes anything. Handlers only use
other modules' public ports, run as the calling user, and return JSON-serialisable data.
"""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.core.entitlements import Entitlements
from app.core.errors import PermissionDeniedError, ValidationAppError
from app.core.pagination import PageParams
from app.modules.applications.public import (
    ApplicationsPort,
    ApplicationStatus,
    Channel,
    JobSnapshot,
)
from app.modules.audit.public import AuditPort, AuditRecord
from app.modules.automation.public import AutomationPort
from app.modules.documents.public import DocumentKind, DocumentsPort
from app.modules.email.public import DraftRequest, EmailKind, EmailPort, MessageInput, Recipient
from app.modules.jobs.public import JobQuery, JobsPort
from app.modules.users.public import UsersPort

MAX_LIST = 50
DESCRIPTION_CHARS = 1200


@dataclass(frozen=True)
class Ports:
    audit: AuditPort
    applications: ApplicationsPort
    jobs: JobsPort
    documents: DocumentsPort
    email: EmailPort
    automation: AutomationPort
    users: UsersPort


@dataclass(frozen=True)
class ToolContext:
    user_id: str
    ports: Ports
    entitlements: Entitlements
    can_write: bool


Handler = Callable[[ToolContext, dict[str, Any]], Awaitable[Any]]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: dict[str, Any]
    handler: Handler
    write: bool = False
    feature: str | None = None
    destructive: bool = False

    def definition(self) -> dict[str, Any]:
        """Claude Messages API tool definition."""
        return {"name": self.name, "description": self.description, "input_schema": self.schema}

    def mcp_definition(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.schema,
            "annotations": {
                "readOnlyHint": not self.write,
                "destructiveHint": self.destructive,
                "openWorldHint": self.name in OPEN_WORLD,
            },
        }


OPEN_WORLD = {"search_jobs", "send_email", "check_email_replies", "start_auto_apply"}


def _obj(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": False,
    }


def _dump(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_dump(v) for v in value]
    return value


def _str(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValidationAppError(f"'{key}' is required")
    return value.strip()


def _limit(args: dict[str, Any], default: int = 20) -> int:
    raw = args.get("limit", default)
    return max(1, min(int(raw) if isinstance(raw, int | float) else default, MAX_LIST))


def _application_summary(app: Any) -> dict[str, Any]:
    data = _dump(app)
    return {
        "id": data["id"],
        "title": data["job"]["title"],
        "company": data["job"]["company"],
        "location": data["job"].get("location"),
        "url": data["job"].get("url"),
        "platform": data["platform"],
        "channel": data["channel"],
        "status": data["status"],
        "applied_at": data.get("applied_at"),
        "last_reply_at": data.get("last_reply_at"),
        "cv_document_id": data.get("cv_document_id"),
        "notes": [n["text"] for n in data.get("notes", [])][-3:],
    }


# -- handlers --------------------------------------------------------------------------------


async def whoami(ctx: ToolContext, _: dict[str, Any]) -> Any:
    user = await ctx.ports.users.get(ctx.user_id)
    counts = await ctx.ports.applications.counts_by_status(ctx.user_id)
    return {
        "name": user.full_name,
        "email": str(user.email),
        "plan_features": sorted(ctx.entitlements.features) or "all",
        "applications_by_status": counts,
        "can_make_changes": ctx.can_write,
    }


async def list_applications(ctx: ToolContext, args: dict[str, Any]) -> Any:
    statuses = [ApplicationStatus(s) for s in args.get("status", [])]
    page = await ctx.ports.applications.search(
        ctx.user_id, statuses, args.get("search"), PageParams(page=1, page_size=_limit(args))
    )
    return {"total": page.total, "items": [_application_summary(a) for a in page.items]}


async def get_application(ctx: ToolContext, args: dict[str, Any]) -> Any:
    app = _dump(await ctx.ports.applications.get(ctx.user_id, _str(args, "application_id")))
    app["job"]["description"] = (app["job"].get("description") or "")[:DESCRIPTION_CHARS]
    return app


async def add_application(ctx: ToolContext, args: dict[str, Any]) -> Any:
    view = await ctx.ports.applications.create_from_snapshot(
        ctx.user_id,
        JobSnapshot(
            title=_str(args, "title"),
            company=_str(args, "company"),
            location=args.get("location"),
            url=args.get("url"),
            salary=args.get("salary"),
        ),
        platform=args.get("platform") or "other",
        channel=Channel(args.get("channel", "link")),
        status=ApplicationStatus(args.get("status", "applied")),
        note=args.get("note"),
        cv_document_id=args.get("cv_document_id"),
    )
    return _application_summary(view)


async def update_application_status(ctx: ToolContext, args: dict[str, Any]) -> Any:
    view = await ctx.ports.applications.set_status(
        ctx.user_id,
        _str(args, "application_id"),
        ApplicationStatus(_str(args, "status")),
        args.get("note"),
        None,
    )
    return _application_summary(view)


async def add_application_note(ctx: ToolContext, args: dict[str, Any]) -> Any:
    view = await ctx.ports.applications.add_note(
        ctx.user_id, _str(args, "application_id"), _str(args, "text")
    )
    return _application_summary(view)


async def search_jobs(ctx: ToolContext, args: dict[str, Any]) -> Any:
    query = JobQuery(
        keywords=_str(args, "keywords"),
        location=args.get("location"),
        days=int(args.get("days", 14)),
    )
    result = await ctx.ports.jobs.fetch(ctx.user_id, query)
    jobs = await ctx.ports.jobs.get_many(ctx.user_id, result.job_ids[: _limit(args)])
    return {
        "sources": [r.model_dump(mode="json") for r in result.reports],
        "jobs": [
            {
                "id": j.id,
                "title": j.title,
                "company": j.company,
                "location": j.location,
                "work_mode": j.work_mode.value,
                "url": j.url,
                "salary": (
                    f"{j.salary_currency or ''} {j.salary_min or ''}-{j.salary_max or ''}".strip()
                    if j.salary_min or j.salary_max
                    else None
                ),
                "posted_at": j.posted_at.isoformat() if j.posted_at else None,
                "skills": j.skills[:12],
                "summary": j.description[:400],
            }
            for j in jobs
        ],
    }


async def list_documents(ctx: ToolContext, args: dict[str, Any]) -> Any:
    kind = DocumentKind(args["kind"]) if args.get("kind") else None
    page = await ctx.ports.documents.search(
        ctx.user_id, kind, args.get("search"), PageParams(page=1, page_size=_limit(args))
    )
    return [
        {"id": d.id, "name": d.name, "kind": d.kind.value, "version": d.version, "pages": d.pages}
        for d in page.items
    ]


async def email_status(ctx: ToolContext, _: dict[str, Any]) -> Any:
    account = await ctx.ports.email.account(ctx.user_id)
    if account is None:
        return {"connected": False}
    return {
        "connected": True,
        "from": f"{account.from_name} <{account.from_address}>",
        "reply_checks": account.imap_enabled,
        "verified_at": account.verified_at.isoformat() if account.verified_at else None,
    }


async def list_emails(ctx: ToolContext, args: dict[str, Any]) -> Any:
    messages = await ctx.ports.email.list_messages(
        ctx.user_id, args.get("application_id"), _limit(args)
    )
    return [
        {
            "id": m.id,
            "application_id": m.application_id,
            "direction": m.direction.value,
            "status": m.status.value,
            "to": [r.email for r in m.to],
            "from": m.from_address,
            "subject": m.subject,
            "body": m.body[:600],
            "sent_at": m.sent_at.isoformat() if m.sent_at else None,
            "received_at": m.received_at.isoformat() if m.received_at else None,
        }
        for m in messages
    ]


async def draft_email_ai(ctx: ToolContext, args: dict[str, Any]) -> Any:
    recipient = None
    if args.get("recipient_email"):
        recipient = Recipient(email=args["recipient_email"], name=args.get("recipient_name", ""))
    view = await ctx.ports.email.draft(
        ctx.user_id,
        DraftRequest(
            application_id=_str(args, "application_id"),
            kind=EmailKind(args.get("kind", "application")),
            recipient=recipient,
            instructions=args.get("instructions"),
        ),
    )
    return _dump(view)


async def create_email(ctx: ToolContext, args: dict[str, Any]) -> Any:
    view = await ctx.ports.email.create(
        ctx.user_id,
        MessageInput(
            application_id=args.get("application_id"),
            kind=EmailKind(args.get("kind", "application")),
            to=[Recipient(email=r["email"], name=r.get("name", "")) for r in args.get("to", [])],
            subject=_str(args, "subject"),
            body=_str(args, "body"),
            attachment_ids=args.get("attachment_ids", []),
        ),
    )
    return {"message_id": view.id, "status": view.status.value, "issues": _dump(view.issues)}


async def send_email(ctx: ToolContext, args: dict[str, Any]) -> Any:
    if args.get("confirm") is not True:
        raise ValidationAppError(
            "Sending needs confirm=true, set only after the user approved this exact email"
        )
    view = await ctx.ports.email.send(ctx.user_id, _str(args, "message_id"), True)
    return {"message_id": view.id, "status": view.status.value, "error": view.error}


async def check_email_replies(ctx: ToolContext, args: dict[str, Any]) -> Any:
    return _dump(await ctx.ports.email.check_replies(ctx.user_id, args.get("application_id")))


async def list_auto_apply_rules(ctx: ToolContext, _: dict[str, Any]) -> Any:
    return [
        {
            "id": r.id,
            "name": r.name,
            "enabled": r.enabled,
            "keywords": r.keywords,
            "location": r.location,
            "cv_document_id": r.cv_document_id,
            "apply_mode": r.apply_mode.value,
            "max_per_day": r.max_per_day,
        }
        for r in await ctx.ports.automation.rules(ctx.user_id)
    ]


async def start_auto_apply(ctx: ToolContext, args: dict[str, Any]) -> Any:
    run = await ctx.ports.automation.start_run(
        ctx.user_id, list(args.get("rule_ids", [])), bool(args.get("dry_run", False))
    )
    return {"run_id": run.id, "status": run.status.value, "dry_run": run.dry_run}


def _run_summary(run: Any, with_items: bool) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": run.id,
        "status": run.status.value,
        "dry_run": run.dry_run,
        "stats": run.stats,
        "error": run.error,
        "created_at": run.created_at.isoformat(),
    }
    if with_items:
        data["items"] = [
            {
                "item_id": i.id,
                "title": i.title,
                "company": i.company,
                "location": i.location,
                "salary": i.salary,
                "url": i.url,
                "rule": i.rule_name,
                "decision": i.decision.value,
                "reason": i.reason,
                "questions": i.questions,
            }
            for i in run.items
        ]
        data["log_tail"] = run.log[-12:]
    return data


async def get_auto_apply_run(ctx: ToolContext, args: dict[str, Any]) -> Any:
    if args.get("run_id"):
        return _run_summary(await ctx.ports.automation.run(ctx.user_id, args["run_id"]), True)
    runs = await ctx.ports.automation.recent_runs(ctx.user_id, _limit(args, 5))
    return [_run_summary(r, False) for r in runs]


async def decide_auto_apply(ctx: ToolContext, args: dict[str, Any]) -> Any:
    run = await ctx.ports.automation.decide_run(
        ctx.user_id,
        _str(args, "run_id"),
        list(args.get("approve", [])),
        list(args.get("reject", [])),
    )
    return _run_summary(run, False)


# -- catalogue -------------------------------------------------------------------------------

STATUS_ENUM = [s.value for s in ApplicationStatus]

TOOLS: list[Tool] = [
    Tool(
        "whoami",
        "The signed-in user's name, email, plan features and how many applications they have "
        "in each status. Call this first when you need context about the user.",
        _obj({}),
        whoami,
    ),
    Tool(
        "list_applications",
        "List the user's tracked job applications, newest first. Filter by status and/or a "
        "search text (title or company).",
        _obj(
            {
                "status": {"type": "array", "items": {"type": "string", "enum": STATUS_ENUM}},
                "search": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIST},
            }
        ),
        list_applications,
        feature="applications",
    ),
    Tool(
        "get_application",
        "Full details of one application: job, notes, timeline and attached CV.",
        _obj({"application_id": {"type": "string"}}, ["application_id"]),
        get_application,
        feature="applications",
    ),
    Tool(
        "add_application",
        "Record a job the user applied to (or saved) outside the app, e.g. by email or on a "
        "company site, so it is tracked with follow-up reminders.",
        _obj(
            {
                "title": {"type": "string"},
                "company": {"type": "string"},
                "location": {"type": "string"},
                "url": {"type": "string"},
                "salary": {"type": "string"},
                "platform": {"type": "string", "description": "indeed, rozee, linkedin, email..."},
                "channel": {"type": "string", "enum": [c.value for c in Channel]},
                "status": {"type": "string", "enum": STATUS_ENUM},
                "note": {"type": "string"},
                "cv_document_id": {"type": "string"},
            },
            ["title", "company"],
        ),
        add_application,
        write=True,
        feature="applications",
    ),
    Tool(
        "update_application_status",
        "Move an application to a new status (applied, interviewing, offer, rejected, saved) "
        "with an optional note.",
        _obj(
            {
                "application_id": {"type": "string"},
                "status": {"type": "string", "enum": STATUS_ENUM},
                "note": {"type": "string"},
            },
            ["application_id", "status"],
        ),
        update_application_status,
        write=True,
        feature="applications",
    ),
    Tool(
        "add_application_note",
        "Add a note to an application's log.",
        _obj(
            {"application_id": {"type": "string"}, "text": {"type": "string"}},
            ["application_id", "text"],
        ),
        add_application_note,
        write=True,
        feature="applications",
    ),
    Tool(
        "search_jobs",
        "Search the job sources connected in the app (not Indeed's site) and return matching "
        "postings. For applying on Indeed use the auto-apply tools.",
        _obj(
            {
                "keywords": {"type": "string"},
                "location": {"type": "string"},
                "days": {"type": "integer", "minimum": 1, "maximum": 60},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIST},
            },
            ["keywords"],
        ),
        search_jobs,
    ),
    Tool(
        "list_documents",
        "List the user's documents (CVs, cover letters) with their ids, e.g. to choose which "
        "CV to attach.",
        _obj(
            {
                "kind": {"type": "string", "enum": [k.value for k in DocumentKind]},
                "search": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIST},
            }
        ),
        list_documents,
    ),
    Tool(
        "email_status",
        "Whether the user's mailbox is connected for sending applications and checking replies.",
        _obj({}),
        email_status,
        feature="email",
    ),
    Tool(
        "list_emails",
        "Emails sent to and received from recruiters, optionally for one application.",
        _obj(
            {
                "application_id": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIST},
            }
        ),
        list_emails,
        feature="email",
    ),
    Tool(
        "draft_email_with_ai",
        "Have the app write a recruiter email (application or follow-up) for an application, "
        "grounded in the user's profile. Creates a draft; nothing is sent.",
        _obj(
            {
                "application_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["application", "follow_up"]},
                "recipient_email": {"type": "string"},
                "recipient_name": {"type": "string"},
                "instructions": {"type": "string"},
            },
            ["application_id"],
        ),
        draft_email_ai,
        write=True,
        feature="ai",
    ),
    Tool(
        "create_email_draft",
        "Create an email draft with your own subject and body, optionally linked to an "
        "application and with documents (e.g. a CV) attached by id. Nothing is sent.",
        _obj(
            {
                "application_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["application", "follow_up", "other"]},
                "to": {
                    "type": "array",
                    "items": _obj(
                        {"email": {"type": "string"}, "name": {"type": "string"}}, ["email"]
                    ),
                },
                "subject": {"type": "string"},
                "body": {"type": "string"},
                "attachment_ids": {"type": "array", "items": {"type": "string"}},
            },
            ["to", "subject", "body"],
        ),
        create_email,
        write=True,
        feature="email",
    ),
    Tool(
        "send_email",
        "Send an email draft from the user's own mailbox. Only call this after you have shown "
        "the user the exact recipient, subject, body and attachments and they said to send it; "
        "then pass confirm=true.",
        _obj(
            {"message_id": {"type": "string"}, "confirm": {"type": "boolean"}},
            ["message_id", "confirm"],
        ),
        send_email,
        write=True,
        feature="email",
        destructive=True,
    ),
    Tool(
        "check_email_replies",
        "Check the mailbox for recruiter replies to sent applications and log them.",
        _obj({"application_id": {"type": "string"}}),
        check_email_replies,
        write=True,
        feature="email",
    ),
    Tool(
        "list_auto_apply_rules",
        "The user's Indeed auto-apply rules: keywords, location, which CV each sends, mode.",
        _obj({}),
        list_auto_apply_rules,
        feature="automation",
    ),
    Tool(
        "start_auto_apply",
        "Start an Indeed auto-apply run in the user's own logged-in Chrome using their rules "
        "(all enabled rules, or the given rule ids). Approve-first rules only collect jobs; "
        "dry_run fills forms but never submits. Returns a run id to check with "
        "get_auto_apply_run.",
        _obj(
            {
                "rule_ids": {"type": "array", "items": {"type": "string"}},
                "dry_run": {"type": "boolean"},
            }
        ),
        start_auto_apply,
        write=True,
        feature="automation",
    ),
    Tool(
        "get_auto_apply_run",
        "Status, jobs found, decisions and log of one auto-apply run (with run_id), or the "
        "most recent runs (without).",
        _obj(
            {
                "run_id": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20},
            }
        ),
        get_auto_apply_run,
        feature="automation",
    ),
    Tool(
        "decide_auto_apply",
        "For a run waiting for approval: apply to the approved item ids and drop the rejected "
        "ones. Only approve jobs the user agreed to.",
        _obj(
            {
                "run_id": {"type": "string"},
                "approve": {"type": "array", "items": {"type": "string"}},
                "reject": {"type": "array", "items": {"type": "string"}},
            },
            ["run_id"],
        ),
        decide_auto_apply,
        write=True,
        feature="automation",
    ),
]

BY_NAME = {tool.name: tool for tool in TOOLS}


def available(entitlements: Entitlements, can_write: bool) -> list[Tool]:
    return [
        t
        for t in TOOLS
        if (t.feature is None or entitlements.has(t.feature)) and (can_write or not t.write)
    ]


async def call(ctx: ToolContext, name: str, args: dict[str, Any]) -> Any:
    tool = BY_NAME.get(name)
    if tool is None:
        raise ValidationAppError(f"Unknown tool '{name}'", code="unknown_tool")
    if tool.feature and not ctx.entitlements.has(tool.feature):
        raise PermissionDeniedError(
            f"'{name}' needs the '{tool.feature}' feature on your plan", code="feature_not_enabled"
        )
    if tool.write and not ctx.can_write:
        raise PermissionDeniedError(
            f"'{name}' makes changes; this key is read-only", code="read_only_key"
        )
    if not tool.write:
        return _dump(await tool.handler(ctx, args))
    try:
        output = _dump(await tool.handler(ctx, args))
    except Exception as exc:
        await _audit_tool(ctx, name, args, error=str(exc)[:300] or type(exc).__name__)
        raise
    await _audit_tool(ctx, name, args, error=None)
    return output


async def _audit_tool(ctx: ToolContext, name: str, args: dict[str, Any], error: str | None) -> None:
    """Every change an agent makes is logged under the user, with the agent as its source."""
    text = json.dumps(args, ensure_ascii=False, default=str)
    await ctx.ports.audit.record_quietly(
        AuditRecord(
            actor_id=ctx.user_id,
            action="agent.tool_call",
            target_type="tool",
            target_id=name,
            changes={
                "tool": name,
                "input": text if len(text) <= 500 else text[:500] + "…",
                "ok": error is None,
                "error": error,
            },
        )
    )
