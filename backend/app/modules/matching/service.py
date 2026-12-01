from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.core.clock import utcnow
from app.core.db import Database
from app.core.errors import ValidationAppError
from app.modules.ai.public import AIPort
from app.modules.candidate.public import CandidateContext, CandidatePort
from app.modules.embeddings.public import SimilarityPort
from app.modules.jobs.public import (
    FetchReport,
    JobQuery,
    JobsPort,
    JobUserState,
    JobView,
    job_match_text,
)
from app.modules.matching.analysis_schema import JobAnalysis
from app.modules.matching.scoring import (
    ComponentScore,
    MatchContext,
    match_strategies,
    scoring_components,
)
from app.modules.system_settings.public import FxPort, SystemSettingsPort

SETTING_KEYS = (
    "matching.weights",
    "matching.strategy",
    "matching.semantic_ranges",
    "matching.must_have_weight",
    "matching.skills_prior",
    "matching.title_stopwords",
    "matching.deal_breaker_cap",
    "matching.results_limit",
)


class MatchResult(BaseModel):
    score: int | None
    components: list[ComponentScore]
    semantic_method: str
    analyzed: bool
    deal_breakers: list[str]
    profile_version: int


class MatchedJob(BaseModel):
    job: JobView
    match: MatchResult | None
    state: JobUserState


class SearchResponse(BaseModel):
    items: list[MatchedJob]
    reports: list[FetchReport]
    profile_ready: bool
    semantic_pending: int


class AnalysisResponse(BaseModel):
    analysis: JobAnalysis
    match: MatchResult
    cached: bool


def _scale(raw: float, low: float, high: float) -> float:
    return max(0.0, min(1.0, (raw - low) / (high - low))) if high > low else 0.0


class MatchingService:
    def __init__(
        self,
        db: Database,
        jobs: JobsPort,
        candidate: CandidatePort,
        similarity: SimilarityPort,
        ai: AIPort,
        settings: SystemSettingsPort,
        fx: FxPort,
    ) -> None:
        self._matches = db["job_matches"]
        self._analyses = db["job_analyses"]
        self._jobs = jobs
        self._candidate = candidate
        self._similarity = similarity
        self._ai = ai
        self._settings = settings
        self._fx = fx

    async def ensure_indexes(self) -> None:
        await self._matches.create_index([("user_id", 1), ("job_id", 1)], unique=True)
        await self._matches.create_index([("user_id", 1), ("computed_at", -1)])
        await self._matches.create_index([("user_id", 1), ("score", -1)])
        await self._analyses.create_index([("user_id", 1), ("job_id", 1)], unique=True)

    async def _settings_map(self) -> dict[str, Any]:
        return {key: await self._settings.get(key) for key in SETTING_KEYS}

    async def _analyses_for(
        self, user_id: str, job_ids: list[str], profile_version: int
    ) -> dict[str, JobAnalysis]:
        cursor = self._analyses.find(
            {"user_id": user_id, "job_id": {"$in": job_ids}, "profile_version": profile_version}
        )
        return {d["job_id"]: JobAnalysis.model_validate(d["analysis"]) async for d in cursor}

    async def score(self, user_id: str, jobs: list[JobView]) -> tuple[dict[str, MatchResult], int]:
        context = await self._candidate.context(user_id)
        if context is None or not jobs:
            return {}, 0
        settings = await self._settings_map()
        similarity = await self._similarity.similarities(
            context.match_text, [job_match_text(j) for j in jobs]
        )
        low, high = settings["matching.semantic_ranges"].get(similarity.method, [0.0, 1.0])
        semantic = (
            {
                job.id: _scale(raw, low, high)
                for job, raw in zip(jobs, similarity.scores, strict=True)
            }
            if similarity.method != "none"
            else {}
        )
        ctx = MatchContext(
            candidate=context,
            semantic=semantic,
            analyses=await self._analyses_for(
                user_id, [j.id for j in jobs], context.profile_version
            ),
            settings=settings,
            usd_to_pkr=await self._fx.usd_to_pkr(),
            candidate_skills={s.name.lower() for s in context.profile.skills}
            | {t.lower() for t in context.profile.tech_stack},
        )
        strategy = match_strategies.get(settings["matching.strategy"])()
        components = [cls() for cls in scoring_components.items().values()]
        results = {}
        for job in jobs:
            scores = [component.score(job, ctx) for component in components]
            combined = strategy.combine(scores, settings["matching.weights"])
            prefs = next((s for s in scores if s.key == "preferences"), None)
            breakers = list(prefs.details.get("deal_breakers", [])) if prefs else []
            score = None if combined is None else round(combined * 100)
            if score is not None and breakers:
                score = min(score, int(settings["matching.deal_breaker_cap"]))
            results[job.id] = MatchResult(
                score=score,
                components=scores,
                semantic_method=similarity.method,
                analyzed=job.id in ctx.analyses,
                deal_breakers=breakers,
                profile_version=context.profile_version,
            )
        await self._persist(user_id, results)
        return results, similarity.pending

    async def _persist(self, user_id: str, results: dict[str, MatchResult]) -> None:
        now = utcnow()
        for job_id, result in results.items():
            skills = next((c for c in result.components if c.key == "skills"), None)
            details = skills.details if skills else {}
            await self._matches.update_one(
                {"user_id": user_id, "job_id": job_id},
                {
                    "$set": {
                        "score": result.score,
                        "profile_version": result.profile_version,
                        "computed_at": now,
                        "missing_skills": details.get("missing", []),
                        "matched_skills": details.get("matched", []),
                    },
                    "$setOnInsert": {"first_matched_at": now},
                },
                upsert=True,
            )

    async def skill_gaps(self, user_id: str, min_score: int, limit: int) -> list[dict[str, Any]]:
        """Skills most often missing from jobs you match well; your learning priorities."""
        pipeline: list[dict[str, Any]] = [
            {"$match": {"user_id": user_id, "score": {"$gte": min_score}}},
            {"$unwind": "$missing_skills"},
            {"$group": {"_id": "$missing_skills", "jobs": {"$sum": 1}}},
            {"$sort": {"jobs": -1}},
            {"$limit": limit},
        ]
        rows = await (await self._matches.aggregate(pipeline)).to_list(length=limit)
        return [{"skill": r["_id"], "jobs": r["jobs"]} for r in rows]

    async def _assemble(
        self, user_id: str, jobs: list[JobView], min_score: int, sort: str
    ) -> tuple[list[MatchedJob], int]:
        results, pending = await self.score(user_id, jobs)
        states = await self._jobs.states(user_id, [j.id for j in jobs])
        items = [
            MatchedJob(job=j, match=results.get(j.id), state=states.get(j.id, JobUserState()))
            for j in jobs
        ]
        if results:
            items = [i for i in items if ((i.match and i.match.score) or 0) >= min_score]
        if sort == "score":
            items.sort(
                key=lambda i: (i.match.score if i.match and i.match.score is not None else -1),
                reverse=True,
            )
        return items, pending

    async def search(
        self, user_id: str, query: JobQuery, min_score: int, sort: str, fetch: bool
    ) -> SearchResponse:
        reports: list[FetchReport] = []
        if fetch:
            reports = (await self._jobs.fetch(user_id, query)).reports
        limit = int(await self._settings.get("matching.results_limit"))
        jobs = await self._jobs.browse(user_id, query, limit)
        items, pending = await self._assemble(user_id, jobs, min_score, sort)
        profile = await self._candidate.context(user_id)
        return SearchResponse(
            items=items,
            reports=reports,
            profile_ready=profile is not None,
            semantic_pending=pending,
        )

    async def saved(self, user_id: str, query: JobQuery) -> list[MatchedJob]:
        jobs = await self._jobs.browse(
            user_id, query, int(await self._settings.get("matching.results_limit")), saved_only=True
        )
        items, _ = await self._assemble(user_id, jobs, 0, "score")
        return items

    async def job_detail(self, user_id: str, job_id: str) -> tuple[MatchedJob, JobAnalysis | None]:
        job = await self._jobs.get(user_id, job_id)
        items, _ = await self._assemble(user_id, [job], 0, "none")
        context = await self._candidate.context(user_id)
        analysis = None
        if context:
            analysis = (await self._analyses_for(user_id, [job_id], context.profile_version)).get(
                job_id
            )
        return items[0], analysis

    async def analysis_for(self, user_id: str, job_id: str) -> JobAnalysis | None:
        context = await self._candidate.context(user_id)
        if context is None:
            return None
        found = await self._analyses_for(user_id, [job_id], context.profile_version)
        return found.get(job_id)

    async def analyze(self, user_id: str, job_id: str) -> AnalysisResponse:
        context: CandidateContext | None = await self._candidate.context(user_id)
        if context is None:
            raise ValidationAppError("Create your candidate profile first", code="no_profile")
        job = await self._jobs.get(user_id, job_id)
        result = await self._ai.run(
            feature="job_analysis",
            user_id=user_id,
            prompt_key="job_analysis",
            variables={
                "job": job.model_dump(
                    mode="json",
                    include={
                        "title",
                        "company",
                        "location",
                        "work_mode",
                        "employment_type",
                        "description",
                        "salary_min",
                        "salary_max",
                        "salary_currency",
                        "salary_period",
                    },
                ),
                "today": utcnow().date().isoformat(),
            },
            output=JobAnalysis,
            cached_context=context.ai_text,
            cache_key={
                "job": job_id,
                "profile": context.profile_version,
                "prefs": context.preferences_version,
            },
        )
        if result.data is None:
            raise ValidationAppError("The job could not be analysed", code="analysis_failed")
        await self._analyses.update_one(
            {"user_id": user_id, "job_id": job_id},
            {
                "$set": {
                    "analysis": result.data.model_dump(mode="json"),
                    "profile_version": context.profile_version,
                    "created_at": utcnow(),
                }
            },
            upsert=True,
        )
        matches, _ = await self.score(user_id, [job])
        return AnalysisResponse(analysis=result.data, match=matches[job_id], cached=result.cached)

    async def recent_matches(
        self, user_id: str, since: datetime, min_score: int, limit: int
    ) -> list[dict[str, Any]]:
        cursor = (
            self._matches.find(
                {
                    "user_id": user_id,
                    "first_matched_at": {"$gte": since},
                    "score": {"$gte": min_score},
                }
            )
            .sort("score", -1)
            .limit(limit)
        )
        return await cursor.to_list(length=limit)

    async def count_new(self, user_id: str, since: datetime, min_score: int) -> int:
        return await self._matches.count_documents(
            {"user_id": user_id, "first_matched_at": {"$gte": since}, "score": {"$gte": min_score}}
        )
