import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, ClassVar

import httpx

from app.core.clock import utcnow
from app.core.registry import Registry
from app.modules.jobs.models import (
    ConfigField,
    ConfigValues,
    HealthResult,
    HealthStatus,
    JobPostingData,
    JobQuery,
    SourceCapabilities,
    SourceDescriptor,
    WorkMode,
)
from app.modules.jobs.text import html_to_text

HEALTH_PROBE_KEYWORDS = "engineer"


@dataclass(frozen=True)
class SourceContext:
    config: ConfigValues
    http: httpx.AsyncClient
    max_results: int
    description_max_chars: int


class SourceNotConfiguredError(Exception):
    pass


class JobSource(ABC):
    """One adapter per platform, registered with @job_sources.register(key); config is in the DB."""

    key: ClassVar[str]
    name: ClassVar[str]
    description: ClassVar[str]
    website: ClassVar[str]
    attribution: ClassVar[str | None] = None
    fields: ClassVar[list[ConfigField]] = []
    capabilities: ClassVar[SourceCapabilities] = SourceCapabilities()

    @classmethod
    def descriptor(cls) -> SourceDescriptor:
        return SourceDescriptor(
            key=cls.key,
            name=cls.name,
            description=cls.description,
            website=cls.website,
            attribution=cls.attribution,
            fields=cls.fields,
            capabilities=cls.capabilities,
        )

    @classmethod
    def missing_fields(cls, config: ConfigValues) -> list[str]:
        return [f.key for f in cls.fields if f.required and not config.get(f.key)]

    @abstractmethod
    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]: ...

    async def health_check(self, ctx: SourceContext) -> HealthResult:
        missing = self.missing_fields(ctx.config)
        if missing:
            return HealthResult(
                status=HealthStatus.NOT_CONFIGURED,
                message=f"Missing: {', '.join(missing)}",
                checked_at=utcnow(),
            )
        if not self.capabilities.searchable:
            return HealthResult(
                status=HealthStatus.OK, message="Import-only source", checked_at=utcnow()
            )
        started = time.perf_counter()
        try:
            await self.search(JobQuery(keywords=HEALTH_PROBE_KEYWORDS, days=30), ctx)
        except Exception as exc:
            return HealthResult(
                status=HealthStatus.ERROR,
                message=f"{type(exc).__name__}: {exc}"[:300],
                latency_ms=(time.perf_counter() - started) * 1000,
                checked_at=utcnow(),
            )
        return HealthResult(
            status=HealthStatus.OK,
            latency_ms=(time.perf_counter() - started) * 1000,
            checked_at=utcnow(),
        )


job_sources: Registry[type[JobSource]] = Registry("job source")


def require(config: ConfigValues, key: str) -> Any:
    value = config.get(key)
    if value in (None, "", []):
        raise SourceNotConfiguredError(f"'{key}' is not configured")
    return value


def keyword_terms(keywords: str) -> list[str]:
    return [t for t in re.split(r"[\s,]+", keywords.lower()) if len(t) > 1]


def matches_keywords(keywords: str, *texts: str | None) -> bool:
    terms = keyword_terms(keywords)
    haystack = " ".join(t for t in texts if t).lower()
    return all(term in haystack for term in terms)


def infer_work_mode(*hints: str | None, remote_flag: bool | None = None) -> WorkMode:
    if remote_flag:
        return WorkMode.REMOTE
    text = " ".join(h for h in hints if h).lower()
    if "hybrid" in text:
        return WorkMode.HYBRID
    if any(word in text for word in ("remote", "anywhere", "work from home", "wfh")):
        return WorkMode.REMOTE
    if text.strip():
        return WorkMode.ONSITE if remote_flag is False else WorkMode.UNKNOWN
    return WorkMode.UNKNOWN


def parse_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 10_000_000_000 else value
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def clean_description(raw: str | None, max_chars: int) -> str:
    return html_to_text(raw or "")[:max_chars]


def to_float(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None
