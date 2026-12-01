from datetime import datetime
from typing import Protocol

from pydantic import BaseModel

from app.modules.jobs.models import JobPostingData, JobQuery, WorkMode

__all__ = ["JobPostingData", "JobQuery", "WorkMode"]


class JobSourceRef(BaseModel):
    source: str
    external_id: str
    url: str
    fetched_at: datetime


class JobView(BaseModel):
    id: str
    title: str
    company: str
    location: str | None
    work_mode: WorkMode
    employment_type: str | None
    description: str
    url: str
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: str | None
    posted_at: datetime | None
    first_seen_at: datetime
    skills: list[str]
    tags: list[str]
    sources: list[JobSourceRef]
    private: bool


def job_match_text(job: JobView) -> str:
    """The text compared with the candidate profile for semantic similarity."""
    return "\n".join([job.title, " ".join(job.skills), job.description[:3000]])


class FetchReport(BaseModel):
    source: str
    fetched: int
    error: str | None
    cached: bool


class FetchResult(BaseModel):
    job_ids: list[str]
    reports: list[FetchReport]


class JobUserState(BaseModel):
    saved: bool = False
    hidden: bool = False
    viewed_at: datetime | None = None


class JobsPort(Protocol):
    async def fetch(self, user_id: str, query: JobQuery) -> FetchResult: ...

    async def get(self, user_id: str, job_id: str) -> JobView: ...

    async def get_many(self, user_id: str, job_ids: list[str]) -> list[JobView]: ...

    async def browse(
        self, user_id: str, query: JobQuery, limit: int, saved_only: bool = False
    ) -> list[JobView]: ...

    async def states(self, user_id: str, job_ids: list[str]) -> dict[str, JobUserState]: ...

    async def counts_by_source(self, since: datetime) -> dict[str, int]: ...
