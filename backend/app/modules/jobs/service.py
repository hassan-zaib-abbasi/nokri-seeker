import asyncio
import csv
import hashlib
import io
import json
from datetime import timedelta
from typing import Any

from bson import ObjectId
from rapidfuzz import fuzz

from app.core.clock import utcnow
from app.core.errors import ValidationAppError
from app.core.logging import get_logger
from app.modules.ai.public import AIPort
from app.modules.candidate.public import SkillCategory, SkillsPort
from app.modules.embeddings.public import SimilarityPort
from app.modules.jobs.models import JobPostingData, JobQuery, WorkMode
from app.modules.jobs.public import (
    FetchReport,
    FetchResult,
    JobUserState,
    JobView,
    job_match_text,
)
from app.modules.jobs.repository import PostingsRepository
from app.modules.jobs.sources.base import parse_datetime, to_float
from app.modules.jobs.sources_service import SourcesService
from app.modules.jobs.text import (
    dedup_key,
    html_to_text,
    normalize,
    normalize_company,
    url_key,
)

logger = get_logger(__name__)
IMPORT_FIELDS = (
    "title",
    "company",
    "location",
    "url",
    "description",
    "posted_at",
    "salary_min",
    "salary_max",
    "salary_currency",
    "employment_type",
    "work_mode",
)


class ParsedJob(JobPostingData):
    url: str = ""


def _view(doc: dict[str, Any]) -> JobView:
    return JobView.model_validate(
        {**doc, "id": str(doc["_id"]), "private": doc.get("owner_user_id") is not None}
    )


class JobsService:
    def __init__(
        self,
        postings: PostingsRepository,
        sources: SourcesService,
        skills: SkillsPort,
        similarity: SimilarityPort,
        ai: AIPort,
        http_factory: Any,
        timeout_seconds: float,
        cache_minutes: int,
        dedup_threshold: int,
        dedup_window_days: int,
        max_days: int,
        import_max_rows: int,
        description_max_chars: int,
    ) -> None:
        self._postings = postings
        self._sources = sources
        self._skills = skills
        self._similarity = similarity
        self._ai = ai
        self._http_factory = http_factory
        self._timeout = timeout_seconds
        self._cache_age = timedelta(minutes=cache_minutes)
        self._dedup_threshold = dedup_threshold
        self._dedup_window = timedelta(days=dedup_window_days)
        self._max_days = max_days
        self._import_max_rows = import_max_rows
        self._description_max_chars = description_max_chars

    async def store(self, job: JobPostingData, owner_user_id: str | None = None) -> str:
        """Upsert one posting, merging it into an existing job when it is the same role."""
        if not job.url:
            raise ValidationAppError(
                "A job needs a link to the original posting", code="job_url_required"
            )
        u_key, d_key = url_key(job.url), dedup_key(job.company, job.title, job.location)
        found = self._skills.find_in_text(f"{job.title}\n{job.description}")
        skills = [
            skill
            for skill in self._skills.normalize_many(found + self._skills.normalize_many(job.tags))
            if self._skills.normalize(skill)[1] not in (None, SkillCategory.SOFT)
        ]
        now = utcnow()
        source_ref = {
            "source": job.source,
            "external_id": job.external_id or job.url,
            "url": job.url,
            "fetched_at": now,
        }
        existing = await self._postings.find_existing(u_key, d_key, owner_user_id)
        if existing is None:
            company_norm = normalize_company(job.company)
            title_norm = normalize(job.title)
            for candidate in await self._postings.fuzzy_candidates(
                company_norm, now - self._dedup_window, owner_user_id
            ):
                if (
                    fuzz.token_set_ratio(title_norm, candidate.get("title_norm", ""))
                    >= self._dedup_threshold
                ):
                    existing = candidate
                    break
        if existing is not None:
            fresher = (
                {"posted_at": job.posted_at}
                if job.posted_at and not existing.get("posted_at")
                else {}
            )
            await self._postings.merge_source(existing["_id"], source_ref, u_key, fresher, skills)
            return str(existing["_id"])
        return await self._postings.insert(
            {
                **job.model_dump(mode="python", exclude={"source", "external_id"}),
                "work_mode": job.work_mode.value,
                "skills": skills,
                "dedup_key": d_key,
                "url_keys": [u_key],
                "company_norm": normalize_company(job.company),
                "title_norm": normalize(job.title),
                "sources": [source_ref],
                "owner_user_id": owner_user_id,
                "first_seen_at": now,
                "last_seen_at": now,
            }
        )

    def _fetch_cache_key(self, source: str, query: JobQuery, config: dict[str, Any]) -> str:
        raw = json.dumps(
            {
                "s": source,
                "q": query.model_dump(mode="json", exclude={"sources"}),
                "c": sorted(config.items(), key=lambda kv: kv[0]),
            },
            default=str,
        )
        return hashlib.sha256(raw.encode()).hexdigest()

    async def _fetch_source(
        self, key: str, config: dict[str, Any], query: JobQuery, http: Any
    ) -> tuple[str, str, list[str] | None, list[JobPostingData], str | None]:
        """Network only (runs in parallel); storing happens afterwards, one job at a time."""
        cache_key = self._fetch_cache_key(key, query, config)
        if self._cache_age.total_seconds() > 0:
            cached = await self._postings.cached_fetch(cache_key, self._cache_age)
            if cached is not None:
                return key, cache_key, cached, [], None
        try:
            jobs = await asyncio.wait_for(
                self._sources.adapter(key).search(query, self._sources.context(config, http)),
                self._timeout,
            )
        except Exception as exc:
            logger.warning("job_source_failed", source=key, error=str(exc))
            message = (
                "timed out"
                if isinstance(exc, asyncio.TimeoutError)
                else f"{type(exc).__name__}: {exc}"
            )
            return key, cache_key, None, [], message[:300]
        return key, cache_key, None, jobs, None

    async def fetch(self, user_id: str, query: JobQuery) -> FetchResult:
        query = query.model_copy(update={"days": min(query.days, self._max_days)})
        chosen = await self._sources.searchable_sources(user_id, query.sources)
        async with self._http_factory() as http:
            outcomes = await asyncio.gather(
                *(self._fetch_source(k, c, query, http) for k, c in chosen)
            )
        reports, all_ids = [], []
        for key, cache_key, cached, jobs, error in outcomes:
            if cached is not None:
                reports.append(
                    FetchReport(source=key, fetched=len(cached), error=None, cached=True)
                )
                all_ids.extend(cached)
                continue
            ids = []
            for job in jobs:
                try:
                    ids.append(await self.store(job.model_copy(update={"source": key})))
                except ValidationAppError:
                    continue
            if error is None:
                await self._postings.store_fetch(cache_key, ids)
                await self._sources.record_sync(key, len(ids))
            reports.append(FetchReport(source=key, fetched=len(ids), error=error, cached=False))
            all_ids.extend(ids)
        jobs_docs = await self._postings.get_many(user_id, list(dict.fromkeys(all_ids)))
        cutoff = utcnow() - timedelta(days=query.days)
        recent = [d for d in jobs_docs if not d.get("posted_at") or d["posted_at"] >= cutoff]
        await self._similarity.queue_texts([job_match_text(_view(d)) for d in recent])
        return FetchResult(job_ids=[str(d["_id"]) for d in recent], reports=reports)

    async def import_text(self, user_id: str, text: str, url: str | None) -> JobView:
        result = await self._ai.run(
            feature="job_parse",
            user_id=user_id,
            prompt_key="job_parse",
            variables={"job_text": text[: self._description_max_chars], "url": url or ""},
            output=ParsedJob,
        )
        if result.data is None:
            raise ValidationAppError("The job text could not be parsed", code="job_parse_failed")
        parsed = result.data.model_copy(
            update={
                "url": url or result.data.url,
                "description": result.data.description or text[: self._description_max_chars],
                "source": "manual",
            }
        )
        if not parsed.url:
            parsed = parsed.model_copy(
                update={"url": f"manual://{hashlib.sha1(text.encode()).hexdigest()}"}
            )
        job_id = await self.store(parsed, owner_user_id=user_id)
        view = await self.get(user_id, job_id)
        await self._similarity.queue_texts([job_match_text(view)])
        return view

    def _rows(self, filename: str, data: bytes) -> list[dict[str, Any]]:
        text = data.decode("utf-8-sig")
        if filename.lower().endswith(".json"):
            payload = json.loads(text)
            rows = payload.get("jobs", payload) if isinstance(payload, dict) else payload
        elif filename.lower().endswith(".csv"):
            rows = list(csv.DictReader(io.StringIO(text)))
        else:
            raise ValidationAppError("Upload a .csv or .json file", code="file_type_not_allowed")
        if not isinstance(rows, list):
            raise ValidationAppError("The file must contain a list of jobs", code="import_invalid")
        if len(rows) > self._import_max_rows:
            raise ValidationAppError(
                "Too many rows in the file", details={"max": self._import_max_rows}
            )
        return [r for r in rows if isinstance(r, dict)]

    async def import_file(self, user_id: str, filename: str, data: bytes) -> dict[str, Any]:
        imported, errors = [], []
        for index, row in enumerate(self._rows(filename, data), start=1):
            values = {k: (row.get(k) or None) for k in IMPORT_FIELDS}
            if not (values["title"] and values["company"] and values["url"]):
                errors.append({"row": index, "error": "title, company and url are required"})
                continue
            try:
                mode = (
                    WorkMode(str(values["work_mode"]).lower())
                    if values["work_mode"]
                    else WorkMode.UNKNOWN
                )
            except ValueError:
                mode = WorkMode.UNKNOWN
            job = JobPostingData(
                title=str(values["title"]),
                company=str(values["company"]),
                location=values["location"],
                work_mode=mode,
                employment_type=values["employment_type"],
                description=html_to_text(str(values["description"] or ""))[
                    : self._description_max_chars
                ],
                url=str(values["url"]),
                salary_min=to_float(values["salary_min"]),
                salary_max=to_float(values["salary_max"]),
                salary_currency=values["salary_currency"],
                posted_at=parse_datetime(values["posted_at"]),
                source="manual",
                external_id=str(values["url"]),
            )
            imported.append(await self.store(job, owner_user_id=user_id))
        views = await self._postings.get_many(user_id, imported)
        await self._similarity.queue_texts([job_match_text(_view(d)) for d in views])
        return {"imported": len(imported), "job_ids": imported, "errors": errors}

    async def get(self, user_id: str, job_id: str) -> JobView:
        return _view(await self._postings.get(user_id, job_id))

    async def get_many(self, user_id: str, job_ids: list[str]) -> list[JobView]:
        return [_view(d) for d in await self._postings.get_many(user_id, job_ids)]

    async def browse(
        self, user_id: str, query: JobQuery, limit: int, saved_only: bool = False
    ) -> list[JobView]:
        only = None
        if saved_only:
            only = [
                ObjectId(i) for i in await self._postings.saved_ids(user_id) if ObjectId.is_valid(i)
            ]
        docs = await self._postings.browse(
            user_id,
            query.keywords,
            query.location,
            query.work_modes,
            utcnow() - timedelta(days=min(query.days, self._max_days)),
            limit,
            only,
        )
        hidden = await self._postings.hidden_ids(user_id) if not saved_only else set()
        return [_view(d) for d in docs if str(d["_id"]) not in hidden]

    async def states(self, user_id: str, job_ids: list[str]) -> dict[str, JobUserState]:
        docs = await self._postings.get_states(user_id, job_ids)
        return {job_id: JobUserState.model_validate(doc) for job_id, doc in docs.items()}

    async def set_state(
        self,
        user_id: str,
        job_id: str,
        saved: bool | None,
        hidden: bool | None,
        viewed: bool = False,
    ) -> JobUserState:
        await self._postings.get(user_id, job_id)
        changes: dict[str, Any] = {}
        if saved is not None:
            changes["saved"] = saved
        if hidden is not None:
            changes["hidden"] = hidden
        if viewed:
            changes["viewed_at"] = utcnow()
        return JobUserState.model_validate(await self._postings.set_state(user_id, job_id, changes))

    async def counts_by_source(self, since: Any) -> dict[str, int]:
        return await self._postings.counts_by_source(since)
