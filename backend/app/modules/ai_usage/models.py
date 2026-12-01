from datetime import datetime

from pydantic import BaseModel

from app.core.repository import MongoModel

DEFAULT_QUOTA_OWNER = "__default__"


class PricingDocument(MongoModel):
    provider: str
    model: str
    input_per_mtok: float
    output_per_mtok: float
    cache_write_per_mtok: float
    cache_read_per_mtok: float
    effective_from: datetime
    created_at: datetime


class QuotaLimits(BaseModel):
    daily_tokens: int | None = None
    monthly_tokens: int | None = None
    daily_cost_usd: float | None = None
    monthly_cost_usd: float | None = None
    warn_ratio: float
    disabled_features: list[str] = []


class QuotaDocument(MongoModel):
    owner: str
    limits: QuotaLimits
    updated_at: datetime
