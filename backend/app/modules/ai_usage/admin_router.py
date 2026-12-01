import csv
import io
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel

from app.core.auth import require_permissions
from app.core.clock import utcnow
from app.core.config import Settings
from app.core.container import provide
from app.core.errors import NotFoundError, ValidationAppError
from app.core.pagination import Page, PageParamsDep
from app.modules.ai_usage.models import QuotaLimits
from app.modules.ai_usage.permissions import AI_PRICING_MANAGE, AI_QUOTAS_MANAGE, AI_USAGE_READ
from app.modules.ai_usage.public import UsageLogView, UsageRow, UsageStatus
from app.modules.ai_usage.repository import GROUPABLE
from app.modules.ai_usage.service import PricingInput, UsageFilters, UsageService
from app.modules.documents.public import TemplateKind, TemplatesPort
from app.modules.users.public import UsersPort

admin_router = APIRouter(tags=["admin: ai usage"])

UsageDep = Annotated[UsageService, Depends(provide(UsageService))]
UsersDep = Annotated[UsersPort, Depends(provide(UsersPort))]
TemplatesDep = Annotated[TemplatesPort, Depends(provide(TemplatesPort))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]

can_read = [Depends(require_permissions(AI_USAGE_READ))]
can_manage_quotas = [Depends(require_permissions(AI_QUOTAS_MANAGE))]
can_manage_pricing = [Depends(require_permissions(AI_PRICING_MANAGE))]


class UsageRowView(UsageRow):
    user_email: str | None = None


class UsageReport(BaseModel):
    date_from: date
    date_to: date
    group_by: list[str]
    rows: list[UsageRowView]
    totals: dict[str, Any]


class PricingView(BaseModel):
    id: str
    provider: str
    model: str
    input_per_mtok: float
    output_per_mtok: float
    cache_write_per_mtok: float
    cache_read_per_mtok: float
    effective_from: str


class QuotaOverrideView(BaseModel):
    user_id: str
    user_email: str | None
    limits: QuotaLimits


def _parse_group_by(raw: str) -> list[str]:
    groups = [g.strip() for g in raw.split(",") if g.strip()]
    invalid = [g for g in groups if g not in GROUPABLE]
    if invalid:
        raise ValidationAppError(
            "Unknown group_by fields", details={"invalid": invalid, "allowed": GROUPABLE}
        )
    return groups


async def _emails(users: UsersPort, user_ids: set[str]) -> dict[str, str]:
    emails: dict[str, str] = {}
    for user_id in user_ids:
        try:
            emails[user_id] = (await users.get(user_id)).email
        except NotFoundError:
            emails[user_id] = "(deleted user)"
    return emails


async def _report(
    usage: UsageService,
    users: UsersPort,
    date_from: date,
    date_to: date,
    group_by: str,
    filters: UsageFilters,
    limit: int | None = None,
) -> UsageReport:
    if date_to < date_from:
        raise ValidationAppError("date_to must be on or after date_from")
    groups = _parse_group_by(group_by)
    rows = await usage.summary(date_from, date_to, groups, filters)
    totals = await usage.totals(rows)
    if limit:
        rows = rows[:limit]
    emails = (
        await _emails(users, {r.keys["user_id"] for r in rows if r.keys.get("user_id")})
        if "user_id" in groups
        else {}
    )
    views = [
        UsageRowView(**row.model_dump(), user_email=emails.get(row.keys.get("user_id", "")))
        for row in rows
    ]
    return UsageReport(
        date_from=date_from, date_to=date_to, group_by=groups, rows=views, totals=totals
    )


def _filters(user_id: str | None, feature: str | None, model: str | None) -> UsageFilters:
    return UsageFilters(user_id=user_id, feature=feature, model=model)


@admin_router.get("/ai-usage/summary", response_model=UsageReport, dependencies=can_read)
async def usage_summary(
    usage: UsageDep,
    users: UsersDep,
    date_from: Annotated[date, Query()],
    date_to: Annotated[date, Query()],
    group_by: Annotated[str, Query()] = "feature",
    user_id: Annotated[str | None, Query()] = None,
    feature: Annotated[str | None, Query()] = None,
    model: Annotated[str | None, Query()] = None,
) -> UsageReport:
    return await _report(
        usage, users, date_from, date_to, group_by, _filters(user_id, feature, model)
    )


@admin_router.get("/ai-usage/top-consumers", response_model=UsageReport, dependencies=can_read)
async def top_consumers(
    usage: UsageDep,
    users: UsersDep,
    settings: SettingsDep,
    date_from: Annotated[date, Query()],
    date_to: Annotated[date, Query()],
) -> UsageReport:
    return await _report(
        usage, users, date_from, date_to, "user_id", UsageFilters(), settings.AI_TOP_CONSUMERS_LIMIT
    )


@admin_router.get("/ai-usage/logs", response_model=Page[UsageLogView], dependencies=can_read)
async def usage_logs(
    usage: UsageDep,
    params: PageParamsDep,
    user_id: Annotated[str | None, Query()] = None,
    feature: Annotated[str | None, Query()] = None,
    model: Annotated[str | None, Query()] = None,
    log_status: Annotated[UsageStatus | None, Query(alias="status")] = None,
) -> Page[UsageLogView]:
    return await usage.logs(_filters(user_id, feature, model), log_status, params)


@admin_router.get("/ai-usage/export", dependencies=can_read)
async def export_usage(
    usage: UsageDep,
    users: UsersDep,
    templates: TemplatesDep,
    date_from: Annotated[date, Query()],
    date_to: Annotated[date, Query()],
    fmt: Annotated[Literal["csv", "pdf"], Query(alias="format")] = "csv",
    group_by: Annotated[str, Query()] = "feature,model",
    user_id: Annotated[str | None, Query()] = None,
    feature: Annotated[str | None, Query()] = None,
    model: Annotated[str | None, Query()] = None,
) -> Response:
    report = await _report(
        usage, users, date_from, date_to, group_by, _filters(user_id, feature, model)
    )
    filename = f"ai-usage-{date_from}-{date_to}.{fmt}"
    disposition = {"Content-Disposition": f'attachment; filename="{filename}"'}
    columns = [*report.group_by, *(["user_email"] if "user_id" in report.group_by else [])]
    if fmt == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        metrics = [
            "requests",
            "errors",
            "cache_hits",
            "input_tokens",
            "output_tokens",
            "cache_write_tokens",
            "cache_read_tokens",
            "cost_usd",
            "avg_latency_ms",
        ]
        writer.writerow([*columns, *metrics, "error_rate"])
        for row in report.rows:
            keys = [
                row.keys.get(c, "") if c != "user_email" else (row.user_email or "")
                for c in columns
            ]
            writer.writerow([*keys, *[getattr(row, m) for m in metrics], round(row.error_rate, 4)])
        return Response(buffer.getvalue(), media_type="text/csv", headers=disposition)
    context = {
        "period": {"date_from": str(date_from), "date_to": str(date_to)},
        "generated_at": utcnow().strftime("%Y-%m-%d %H:%M UTC"),
        "group_by": report.group_by,
        "rows": [
            {
                **row.model_dump(),
                "keys": {
                    **row.keys,
                    **(
                        {"user_id": row.user_email or row.keys.get("user_id", "")}
                        if row.user_email
                        else {}
                    ),
                },
            }
            for row in report.rows
        ],
        "totals": report.totals,
    }
    pdf = await templates.render(None, TemplateKind.USAGE_REPORT, "pdf", context)
    return Response(pdf, media_type="application/pdf", headers=disposition)


@admin_router.get("/ai-pricing", response_model=list[PricingView], dependencies=can_read)
async def list_pricing(usage: UsageDep) -> list[PricingView]:
    return [
        PricingView(
            **p.model_dump(exclude={"effective_from", "created_at"}),
            effective_from=p.effective_from.isoformat(),
        )
        for p in await usage.list_pricing()
    ]


@admin_router.post(
    "/ai-pricing", response_model=PricingView, status_code=201, dependencies=can_manage_pricing
)
async def set_pricing(body: PricingInput, usage: UsageDep) -> PricingView:
    p = await usage.set_pricing(body)
    return PricingView(
        **p.model_dump(exclude={"effective_from", "created_at"}),
        effective_from=p.effective_from.isoformat(),
    )


@admin_router.get("/ai-quotas/default", response_model=QuotaLimits, dependencies=can_manage_quotas)
async def get_default_quota(usage: UsageDep) -> QuotaLimits:
    return await usage.default_limits()


@admin_router.put("/ai-quotas/default", response_model=QuotaLimits, dependencies=can_manage_quotas)
async def set_default_quota(body: QuotaLimits, usage: UsageDep) -> QuotaLimits:
    return await usage.set_default_limits(body)


@admin_router.get(
    "/ai-quotas/users", response_model=list[QuotaOverrideView], dependencies=can_manage_quotas
)
async def list_quota_overrides(usage: UsageDep, users: UsersDep) -> list[QuotaOverrideView]:
    overrides = await usage.overrides()
    emails = await _emails(users, {owner for owner, _ in overrides})
    return [
        QuotaOverrideView(user_id=o, user_email=emails.get(o), limits=limits)
        for o, limits in overrides
    ]


@admin_router.get(
    "/ai-quotas/users/{user_id}", response_model=QuotaLimits | None, dependencies=can_manage_quotas
)
async def get_user_quota(user_id: str, usage: UsageDep) -> QuotaLimits | None:
    return await usage.user_override(user_id)


@admin_router.put(
    "/ai-quotas/users/{user_id}", response_model=QuotaLimits, dependencies=can_manage_quotas
)
async def set_user_quota(
    user_id: str, body: QuotaLimits, usage: UsageDep, users: UsersDep
) -> QuotaLimits:
    await users.get(user_id)
    return await usage.set_user_override(user_id, body)


@admin_router.delete(
    "/ai-quotas/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=can_manage_quotas,
)
async def clear_user_quota(user_id: str, usage: UsageDep) -> Response:
    await usage.clear_user_override(user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin_router.get("/ai-quotas/users/{user_id}/status", dependencies=can_manage_quotas)
async def user_quota_status(user_id: str, usage: UsageDep) -> dict[str, Any]:
    return (await usage.status_for(user_id)).model_dump()
