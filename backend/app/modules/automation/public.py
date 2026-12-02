"""Automation: per-user rules that search job boards in the user's own browser and apply.

The runner attaches to a Chrome the user has started with remote debugging and is logged in
to, so no board credentials are stored. Every applied job is written back to Applications
with the CV that was used, and every run keeps a log the user can read.
"""

from datetime import datetime
from enum import Enum
from typing import Protocol

from pydantic import BaseModel, Field


class ApplyMode(str, Enum):
    APPROVE_FIRST = "approve_first"
    AUTO_SUBMIT = "auto_submit"


class RunStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ItemDecision(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    APPLIED = "applied"
    SKIPPED = "skipped"
    REJECTED = "rejected"
    NEEDS_INPUT = "needs_input"
    ERROR = "error"


class RelocationAnswer(str, Enum):
    BASED_HERE = "based_here"
    OPEN = "open"
    NOT_OPEN = "not_open"


class ScreenerAnswers(BaseModel):
    """Defaults the runner uses for employer screener questions it recognises."""

    years_experience: int | None = Field(default=None, ge=0, le=60)
    current_salary: str | None = Field(default=None, max_length=60)
    expected_salary: str | None = Field(default=None, max_length=60)
    notice_period: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    night_shift_ok: bool = True
    onsite_ok: bool = True
    relocation: RelocationAnswer = RelocationAnswer.BASED_HERE
    cover_letter: str | None = Field(default=None, max_length=4000)
    extra: dict[str, str] = Field(default_factory=dict)
    """Question substring (case-insensitive) -> answer, for anything else that repeats."""


class RuleView(BaseModel):
    id: str
    name: str
    enabled: bool
    priority: int
    keywords: list[str]
    skip_keywords: list[str]
    location: str
    radius_km: int
    cv_document_id: str | None
    salary_floor: int | None
    max_per_day: int
    apply_mode: ApplyMode
    answers: ScreenerAnswers
    created_at: datetime
    updated_at: datetime


class RunItemView(BaseModel):
    id: str
    rule_id: str
    rule_name: str
    external_id: str
    title: str
    company: str
    location: str | None
    url: str
    salary: str | None
    easy_apply: bool
    decision: ItemDecision
    reason: str | None
    questions: list[str]
    cv_document_id: str | None
    application_id: str | None
    updated_at: datetime


class RunView(BaseModel):
    id: str
    status: RunStatus
    trigger: str
    dry_run: bool
    rule_ids: list[str]
    stats: dict[str, int]
    items: list[RunItemView]
    log: list[str]
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class SettingsView(BaseModel):
    cdp_url: str
    daily_cap: int
    applied_today: int
    updated_at: datetime | None


class AutomationPort(Protocol):
    async def applied_since(self, user_id: str, since: datetime) -> int: ...

    async def rules(self, user_id: str) -> list[RuleView]: ...

    async def start_run(self, user_id: str, rule_ids: list[str], dry_run: bool) -> RunView: ...

    async def run(self, user_id: str, run_id: str) -> RunView: ...

    async def recent_runs(self, user_id: str, limit: int) -> list[RunView]: ...

    async def decide_run(
        self, user_id: str, run_id: str, approve: list[str], reject: list[str]
    ) -> RunView: ...
