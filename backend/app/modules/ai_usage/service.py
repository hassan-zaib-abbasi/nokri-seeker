import json
from collections import defaultdict
from collections.abc import Awaitable, Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel, TypeAdapter

from app.core.clock import day_key, local_date, local_day_range, month_key, utcnow
from app.core.db import Document
from app.core.entitlements import UNRESTRICTED, Entitlements
from app.core.logging import get_logger
from app.core.pagination import Page, PageParams
from app.modules.ai_usage.models import (
    DEFAULT_QUOTA_OWNER,
    PricingDocument,
    QuotaLimits,
)
from app.modules.ai_usage.public import (
    AI_FEATURE,
    AIFeatureDisabledError,
    AIQuotaExceededError,
    PeriodUsage,
    QuotaStatus,
    UsageLogView,
    UsageRecord,
    UsageRow,
    UsageStatus,
)
from app.modules.ai_usage.repository import (
    GROUPABLE,
    SUM_FIELDS,
    PricingRepository,
    QuotasRepository,
    UsageLogsRepository,
)

logger = get_logger(__name__)
PRICING_SEED_FILE = "ai_pricing.json"
TOKENS_PER_UNIT = 1_000_000


class PricingSeed(BaseModel):
    provider: str
    model: str
    input_per_mtok: float
    output_per_mtok: float
    cache_write_per_mtok: float
    cache_read_per_mtok: float


class PricingInput(PricingSeed):
    pass


class UsageFilters(BaseModel):
    user_id: str | None = None
    feature: str | None = None
    model: str | None = None

    def as_match(self) -> Document:
        return {k: v for k, v in self.model_dump().items() if v}


def compute_cost(price: PricingDocument | None, record: UsageRecord) -> float:
    if price is None:
        return 0.0
    return (
        record.input_tokens * price.input_per_mtok
        + record.output_tokens * price.output_per_mtok
        + record.cache_write_tokens * price.cache_write_per_mtok
        + record.cache_read_tokens * price.cache_read_per_mtok
    ) / TOKENS_PER_UNIT


def _row(doc: Document, group_by: list[str]) -> UsageRow:
    requests = int(doc.get("requests", 0))
    return UsageRow(
        keys={key: str(doc["_id"].get(key) or "") for key in group_by},
        requests=requests,
        errors=int(doc.get("errors", 0)),
        cache_hits=int(doc.get("cache_hits", 0)),
        input_tokens=int(doc.get("input_tokens", 0)),
        output_tokens=int(doc.get("output_tokens", 0)),
        cache_write_tokens=int(doc.get("cache_write_tokens", 0)),
        cache_read_tokens=int(doc.get("cache_read_tokens", 0)),
        cost_usd=float(doc.get("cost_usd", 0.0)),
        avg_latency_ms=float(doc.get("latency_ms_sum", 0.0)) / requests if requests else 0.0,
        error_rate=int(doc.get("errors", 0)) / requests if requests else 0.0,
    )


def _merge(docs: list[Document]) -> list[Document]:
    merged: dict[str, Document] = {}
    numeric = ("requests", "errors", "cache_hits", "latency_ms_sum", *SUM_FIELDS)
    for doc in docs:
        key = json.dumps(doc["_id"], sort_keys=True, default=str)
        target = merged.setdefault(key, {"_id": doc["_id"], **{n: 0 for n in numeric}})
        for field in numeric:
            target[field] += doc.get(field, 0)
    return list(merged.values())


class UsageService:
    def __init__(
        self,
        logs: UsageLogsRepository,
        pricing: PricingRepository,
        quotas: QuotasRepository,
        timezone: str,
        log_payloads: bool,
        default_limits: QuotaLimits,
        seed_dir: Path,
        rollup_lookback_days: int,
        entitlements: Callable[[str], Awaitable[Entitlements]] | None = None,
    ) -> None:
        self._entitlements = entitlements
        self._logs = logs
        self._pricing = pricing
        self._quotas = quotas
        self._tz = timezone
        self._log_payloads = log_payloads
        self._default_limits = default_limits
        self._seed_dir = seed_dir
        self._lookback = rollup_lookback_days

    async def seed(self) -> None:
        await self._quotas.insert_if_missing(DEFAULT_QUOTA_OWNER, self._default_limits)
        path = self._seed_dir / PRICING_SEED_FILE
        if not path.exists():
            return
        seeds = TypeAdapter(list[PricingSeed]).validate_python(json.loads(path.read_text("utf-8")))
        epoch = utcnow().replace(year=2000, month=1, day=1)
        for seed in seeds:
            await self._pricing.insert_if_missing(
                {**seed.model_dump(), "effective_from": epoch, "created_at": utcnow()}
            )

    async def _granted(self, user_id: str) -> Entitlements:
        return await self._entitlements(user_id) if self._entitlements else UNRESTRICTED

    async def limits_for(self, user_id: str, granted: Entitlements | None = None) -> QuotaLimits:
        """Admin per-user override, then the plan's limits, then the platform default."""
        override = await self._quotas.get(user_id)
        if override:
            return override.limits
        default_doc = await self._quotas.get(DEFAULT_QUOTA_OWNER)
        default = default_doc.limits if default_doc else self._default_limits
        plan = (granted or await self._granted(user_id)).limits
        if plan is None:
            return default
        return default.model_copy(
            update={
                "daily_tokens": plan.daily_tokens,
                "monthly_tokens": plan.monthly_tokens,
                "daily_cost_usd": plan.daily_cost_usd,
                "monthly_cost_usd": plan.monthly_cost_usd,
            }
        )

    async def status_for(self, user_id: str) -> QuotaStatus:
        granted = await self._granted(user_id)
        limits = await self.limits_for(user_id, granted)
        now = utcnow()
        periods = []
        for period, key, token_limit, cost_limit in (
            ("day", day_key(now, self._tz), limits.daily_tokens, limits.daily_cost_usd),
            ("month", month_key(now, self._tz), limits.monthly_tokens, limits.monthly_cost_usd),
        ):
            counter = await self._logs.counter(user_id, period, key) or {}
            periods.append(
                PeriodUsage(
                    period=period,
                    period_key=key,
                    tokens=int(counter.get("tokens", 0)),
                    cost_usd=float(counter.get("cost_usd", 0.0)),
                    requests=int(counter.get("requests", 0)),
                    token_limit=token_limit or None,
                    cost_limit_usd=cost_limit or None,
                )
            )
        highest = max(p.ratio for p in periods)
        return QuotaStatus(
            allowed=highest < 1,
            warning=highest >= limits.warn_ratio,
            warn_ratio=limits.warn_ratio,
            periods=periods,
            disabled_features=limits.disabled_features,
            ai_enabled=granted.has(AI_FEATURE),
            plan_name=granted.plan_name,
        )

    async def check(self, user_id: str | None, feature: str) -> QuotaStatus:
        if user_id is None:
            return QuotaStatus(
                allowed=True, warning=False, warn_ratio=1, periods=[], disabled_features=[]
            )
        status = await self.status_for(user_id)
        if not status.ai_enabled:
            raise AIFeatureDisabledError(
                "AI is not enabled for your account. Ask an admin or upgrade your plan.",
                code="ai_not_enabled",
            )
        if feature in status.disabled_features:
            raise AIFeatureDisabledError(
                "This AI feature is disabled for your account", details={"feature": feature}
            )
        if not status.allowed:
            exceeded = [p.model_dump() for p in status.periods if p.ratio >= 1]
            raise AIQuotaExceededError(
                "Your AI usage quota is exhausted. It resets at the start of the next period.",
                details={"periods": exceeded},
            )
        return status

    async def record(self, record: UsageRecord) -> float:
        now = utcnow()
        price = await self._pricing.current(record.provider, record.model, now)
        if price is None and record.status is UsageStatus.SUCCESS:
            logger.warning("ai_pricing_missing", provider=record.provider, model=record.model)
        cost = compute_cost(price, record)
        data = record.model_dump(mode="json", exclude={"prompt", "response"})
        log_id = await self._logs.insert(
            {**data, "cost_usd": cost, "priced": price is not None, "created_at": now}
        )
        if self._log_payloads and (record.prompt or record.response):
            await self._logs.insert_payload(log_id, record.prompt, record.response)
        tokens = (
            record.input_tokens
            + record.output_tokens
            + record.cache_write_tokens
            + record.cache_read_tokens
        )
        if record.user_id and (tokens or cost):
            await self._logs.increment_counter(
                record.user_id, "day", day_key(now, self._tz), tokens, cost
            )
            await self._logs.increment_counter(
                record.user_id, "month", month_key(now, self._tz), tokens, cost
            )
        return cost

    async def rollup(self) -> None:
        today = local_date(utcnow(), self._tz)
        start, end = local_day_range(today - timedelta(days=self._lookback), today, self._tz)
        await self._logs.rollup(start, end, self._tz)

    async def summary(
        self, first: date, last: date, group_by: list[str], filters: UsageFilters
    ) -> list[UsageRow]:
        dimensions = [g for g in group_by if g in GROUPABLE]
        match = filters.as_match()
        today = local_date(utcnow(), self._tz)
        docs: list[Document] = []
        if first < today:
            docs += await self._logs.aggregate_daily(
                first.isoformat(),
                min(last, today - timedelta(days=1)).isoformat(),
                dimensions,
                match,
            )
        if last >= today:
            start, end = local_day_range(max(first, today), last, self._tz)
            docs += await self._logs.aggregate_raw(start, end, dimensions, match, self._tz)
        rows = [_row(doc, dimensions) for doc in _merge(docs)]
        return sorted(rows, key=lambda r: (-r.cost_usd, *r.keys.values()))

    async def totals(self, rows: list[UsageRow]) -> dict[str, Any]:
        totals: dict[str, Any] = defaultdict(float)
        latency_weighted = 0.0
        for row in rows:
            for field in ("requests", "errors", "cache_hits", *SUM_FIELDS):
                totals[field] += getattr(row, field)
            latency_weighted += row.avg_latency_ms * row.requests
        requests = totals["requests"]
        totals["avg_latency_ms"] = latency_weighted / requests if requests else 0.0
        totals["error_rate"] = totals["errors"] / requests if requests else 0.0
        return {
            k: (int(v) if k not in ("cost_usd", "avg_latency_ms", "error_rate") else v)
            for k, v in totals.items()
        }

    async def logs(
        self, filters: UsageFilters, status: UsageStatus | None, params: PageParams
    ) -> Page[UsageLogView]:
        query = filters.as_match()
        if status:
            query["status"] = status.value
        items, total = await self._logs.search_logs(query, params)
        return Page(items=items, total=total, page=params.page, page_size=params.page_size)

    async def list_pricing(self) -> list[PricingDocument]:
        return await self._pricing.list_current()

    async def set_pricing(self, data: PricingInput) -> PricingDocument:
        now = utcnow()
        return await self._pricing.insert(
            {**data.model_dump(), "effective_from": now, "created_at": now}
        )

    async def default_limits(self) -> QuotaLimits:
        doc = await self._quotas.get(DEFAULT_QUOTA_OWNER)
        return doc.limits if doc else self._default_limits

    async def set_default_limits(self, limits: QuotaLimits) -> QuotaLimits:
        return (await self._quotas.upsert(DEFAULT_QUOTA_OWNER, limits)).limits

    async def user_override(self, user_id: str) -> QuotaLimits | None:
        doc = await self._quotas.get(user_id)
        return doc.limits if doc else None

    async def set_user_override(self, user_id: str, limits: QuotaLimits) -> QuotaLimits:
        return (await self._quotas.upsert(user_id, limits)).limits

    async def clear_user_override(self, user_id: str) -> None:
        await self._quotas.delete(user_id)

    async def overrides(self) -> list[tuple[str, QuotaLimits]]:
        return [(d.owner, d.limits) for d in await self._quotas.overrides(DEFAULT_QUOTA_OWNER)]
