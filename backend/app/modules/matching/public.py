from datetime import datetime
from typing import Any, Protocol

from app.modules.jobs.public import JobQuery, JobView
from app.modules.matching.analysis_schema import JobAnalysis
from app.modules.matching.service import MatchResult, SearchResponse


class MatchingPort(Protocol):
    async def search(
        self, user_id: str, query: JobQuery, min_score: int, sort: str, fetch: bool
    ) -> SearchResponse: ...

    async def score(
        self, user_id: str, jobs: list[JobView]
    ) -> tuple[dict[str, MatchResult], int]: ...

    async def recent_matches(
        self, user_id: str, since: datetime, min_score: int, limit: int
    ) -> list[dict[str, Any]]: ...

    async def count_new(self, user_id: str, since: datetime, min_score: int) -> int: ...

    async def skill_gaps(
        self, user_id: str, min_score: int, limit: int
    ) -> list[dict[str, Any]]: ...

    async def analysis_for(self, user_id: str, job_id: str) -> JobAnalysis | None: ...


__all__ = ["JobAnalysis", "MatchResult", "MatchingPort", "SearchResponse"]
