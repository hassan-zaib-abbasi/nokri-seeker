from datetime import datetime
from enum import Enum
from typing import Protocol

from pydantic import BaseModel

from app.core.errors import AppError

AI_FEATURE = "ai"


class UsageStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"
    CACHE_HIT = "cache_hit"
    REFUSED = "refused"
    QUOTA_BLOCKED = "quota_blocked"


class UsageRecord(BaseModel):
    request_id: str
    user_id: str | None
    feature: str
    provider: str
    model: str
    status: UsageStatus
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    latency_ms: float = 0
    error: str | None = None
    prompt: str | None = None
    response: str | None = None


class PeriodUsage(BaseModel):
    period: str
    period_key: str
    tokens: int
    cost_usd: float
    requests: int
    token_limit: int | None
    cost_limit_usd: float | None

    @property
    def ratio(self) -> float:
        ratios = [0.0]
        if self.token_limit:
            ratios.append(self.tokens / self.token_limit)
        if self.cost_limit_usd:
            ratios.append(self.cost_usd / self.cost_limit_usd)
        return max(ratios)


class QuotaStatus(BaseModel):
    allowed: bool
    warning: bool
    warn_ratio: float
    periods: list[PeriodUsage]
    disabled_features: list[str]
    ai_enabled: bool = True
    plan_name: str | None = None


class AIQuotaExceededError(AppError):
    status_code = 429
    code = "ai_quota_exceeded"


class AIFeatureDisabledError(AppError):
    status_code = 403
    code = "ai_feature_disabled"


class AIUsagePort(Protocol):
    async def check(self, user_id: str | None, feature: str) -> QuotaStatus: ...

    async def record(self, record: UsageRecord) -> float: ...

    async def status_for(self, user_id: str) -> QuotaStatus: ...


class UsageRow(BaseModel):
    keys: dict[str, str]
    requests: int
    errors: int
    cache_hits: int
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    cost_usd: float
    avg_latency_ms: float
    error_rate: float


class UsageLogView(BaseModel):
    id: str
    request_id: str
    user_id: str | None
    feature: str
    provider: str
    model: str
    status: UsageStatus
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    cost_usd: float
    latency_ms: float
    error: str | None
    created_at: datetime
