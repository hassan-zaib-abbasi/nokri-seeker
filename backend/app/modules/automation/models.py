from datetime import datetime
from typing import Any

from pydantic import Field

from app.core.repository import MongoModel
from app.modules.automation.public import ApplyMode, ItemDecision, RunStatus, ScreenerAnswers


class AutomationRule(MongoModel):
    user_id: str
    name: str
    enabled: bool = True
    priority: int = 100
    keywords: list[str]
    skip_keywords: list[str] = Field(default_factory=list)
    location: str
    radius_km: int = 25
    cv_document_id: str | None = None
    salary_floor: int | None = None
    max_per_day: int = 5
    apply_mode: ApplyMode = ApplyMode.APPROVE_FIRST
    answers: ScreenerAnswers = Field(default_factory=ScreenerAnswers)
    created_at: datetime
    updated_at: datetime


class RunItem(MongoModel):
    rule_id: str
    rule_name: str
    external_id: str
    title: str
    company: str
    location: str | None = None
    url: str
    salary: str | None = None
    easy_apply: bool = False
    decision: ItemDecision = ItemDecision.PENDING
    reason: str | None = None
    questions: list[str] = Field(default_factory=list)
    cv_document_id: str | None = None
    application_id: str | None = None
    updated_at: datetime


class AutomationRun(MongoModel):
    user_id: str
    status: RunStatus = RunStatus.QUEUED
    trigger: str = "manual"
    dry_run: bool = False
    rule_ids: list[str] = Field(default_factory=list)
    stats: dict[str, int] = Field(default_factory=dict)
    items: list[RunItem] = Field(default_factory=list)
    log: list[str] = Field(default_factory=list)
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class AutomationSettings(MongoModel):
    user_id: str
    cdp_url: str
    daily_cap: int = 10
    updated_at: datetime


class AppliedJob(MongoModel):
    """One row per job the runner applied to; also the 'already seen' list for dedup."""

    user_id: str
    external_id: str
    url: str
    run_id: str
    application_id: str | None = None
    applied_at: datetime
    extra: dict[str, Any] = Field(default_factory=dict)
