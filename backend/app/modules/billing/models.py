from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Feature(BaseModel):
    key: str
    name: str
    description: str


class PlanInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=500)
    price: float = Field(ge=0)
    duration_days: int = Field(ge=0, description="0 = never expires")
    features: list[str] = []
    daily_tokens: int | None = Field(default=None, ge=0, description="None = no limit")
    monthly_tokens: int | None = Field(default=None, ge=0)
    daily_cost_usd: float | None = Field(default=None, ge=0)
    monthly_cost_usd: float | None = Field(default=None, ge=0)
    highlights: list[str] = Field(default=[], max_length=12)
    is_default: bool = False
    active: bool = True
    sort_order: int = 0


class NewPlan(PlanInput):
    key: str = Field(pattern=r"^[a-z0-9_-]{2,40}$")


class PlanView(NewPlan):
    currency: str
    updated_at: datetime


class SubscriptionSource(str, Enum):
    DEFAULT = "default"
    REQUEST = "request"
    ADMIN = "admin"


class SubscriptionView(BaseModel):
    user_id: str
    plan: PlanView
    started_at: datetime | None
    expires_at: datetime | None
    expired: bool
    source: SubscriptionSource
    feature_overrides: dict[str, bool]
    features: list[str]
    unrestricted: bool


class SubscriptionUpdate(BaseModel):
    plan_key: str
    expires_at: datetime | None = None
    feature_overrides: dict[str, bool] = {}


class RequestStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class PlanRequestView(BaseModel):
    id: str
    user_id: str
    user_email: str | None = None
    plan_key: str
    plan_name: str
    amount: float
    currency: str
    duration_days: int
    payment_method: str
    transaction_ref: str
    note: str | None
    proof_name: str
    proof_mime: str
    status: RequestStatus
    admin_note: str | None
    decided_by: str | None
    decided_at: datetime | None
    created_at: datetime


class Decision(BaseModel):
    note: str | None = Field(default=None, max_length=1000)
    duration_days: int | None = Field(default=None, ge=0)


class PaymentMethod(BaseModel):
    name: str
    details: str


class PaymentInfo(BaseModel):
    currency: str
    instructions: str
    methods: list[PaymentMethod]
