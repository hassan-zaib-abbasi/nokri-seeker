import re
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator

INVISIBLE = re.compile("[\\u200b-\\u200f\\u2060\\ufeff]")


class WorkMode(str, Enum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class JobPostingData(BaseModel):
    """The shape every source adapter returns. Missing information stays None."""

    title: str
    company: str
    location: str | None = None
    work_mode: WorkMode = WorkMode.UNKNOWN
    employment_type: str | None = None
    description: str = ""
    url: str
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    posted_at: datetime | None = None
    tags: list[str] = []
    source: str = ""
    external_id: str = ""

    @field_validator("title", "company", "location", mode="before")
    @classmethod
    def _strip_invisible(cls, value: object) -> object:
        return " ".join(INVISIBLE.sub("", value).split()) if isinstance(value, str) else value


class JobQuery(BaseModel):
    keywords: str = Field(default="", max_length=200)
    location: str | None = Field(default=None, max_length=120)
    work_modes: list[WorkMode] = []
    days: int = Field(default=14, ge=1)
    sources: list[str] | None = None


class FieldKind(str, Enum):
    TEXT = "text"
    SECRET = "secret"
    NUMBER = "number"
    LIST = "list"
    BOOLEAN = "boolean"


class ConfigField(BaseModel):
    key: str
    label: str
    kind: FieldKind = FieldKind.TEXT
    required: bool = False
    help: str | None = None
    user_overridable: bool = False


class HealthStatus(str, Enum):
    OK = "ok"
    ERROR = "error"
    NOT_CONFIGURED = "not_configured"
    UNKNOWN = "unknown"


class HealthResult(BaseModel):
    status: HealthStatus
    message: str | None = None
    latency_ms: float | None = None
    checked_at: datetime | None = None


class SourceCapabilities(BaseModel):
    searchable: bool = True
    keyword_filter: bool = True
    location_filter: bool = False
    date_filter: bool = False
    remote_only: bool = False


class SourceDescriptor(BaseModel):
    key: str
    name: str
    description: str
    website: str
    attribution: str | None
    fields: list[ConfigField]
    capabilities: SourceCapabilities


ConfigValues = dict[str, Any]
