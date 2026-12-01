import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import BaseModel, TypeAdapter

from app.core.errors import NotFoundError, ValidationAppError
from app.core.events import EventBus
from app.modules.ai.public import AIPort
from app.modules.candidate.events import PROFILE_UPDATED
from app.modules.candidate.profile_schema import (
    Experience,
    Preferences,
    Proficiency,
    ProfileContent,
    Skill,
)
from app.modules.candidate.public import CandidateContext, PreferencesVersion, ProfileVersion
from app.modules.candidate.repository import DraftsRepository, VersionedRepository
from app.modules.candidate.skills import SkillsService
from app.modules.documents.public import DocumentKind, DocumentsPort
from app.modules.embeddings.public import SimilarityPort

PROFICIENCY_RANK = {p: i for i, p in enumerate(Proficiency)}


def _rank(skill: Skill) -> int:
    return PROFICIENCY_RANK[skill.proficiency] if skill.proficiency else -1


ID_PREFIXES = {
    "experience": "exp",
    "education": "edu",
    "certifications": "cert",
    "projects": "proj",
}


class CompletenessRule(BaseModel):
    key: str
    weight: int
    source: str
    field: str | None = None
    fields: list[str] = []
    min_items: int | None = None


class Completeness(BaseModel):
    score: int
    missing: list[str]


class ProfileDraft(BaseModel):
    content: ProfileContent
    source_document_id: str


class VersionSummary(BaseModel):
    version: int
    is_current: bool
    source: str | None = None
    created_at: Any


def _merge_skills(skills: list[Skill], normalizer: SkillsService) -> list[Skill]:
    merged: dict[str, Skill] = {}
    for skill in skills:
        name, category = normalizer.normalize(skill.name)
        candidate = skill.model_copy(update={"name": name, "category": category or skill.category})
        existing = merged.get(name.lower())
        if existing is None:
            merged[name.lower()] = candidate
            continue
        better = candidate if _rank(candidate) > _rank(existing) else existing
        years = max(filter(None, [existing.years, candidate.years]), default=None)
        merged[name.lower()] = better.model_copy(update={"years": years})
    return list(merged.values())


YEAR_MONTH = re.compile(r"(\d{4})(?:-(\d{1,2}))?")


def _month_index(value: str | None, today: date, is_end: bool) -> int | None:
    if not value:
        return today.year * 12 + today.month - 1 if is_end else None
    match = YEAR_MONTH.search(value)
    if not match:
        return None
    month = int(match.group(2)) if match.group(2) else (12 if is_end else 1)
    return int(match.group(1)) * 12 + month - 1


def estimate_experience_years(experience: list[Experience], today: date) -> float | None:
    """Union of employment periods in months, so overlapping roles are not double counted."""
    months: set[int] = set()
    for role in experience:
        start = _month_index(role.start, today, is_end=False)
        end = _month_index(None if role.current else role.end, today, is_end=True)
        if start is not None and end is not None and end >= start:
            months.update(range(start, end + 1))
    return round(len(months) / 12, 1) if months else None


def prepare_content(content: ProfileContent, normalizer: SkillsService) -> ProfileContent:
    """Canonical skill names and stable ids that generated documents can cite."""
    updates: dict[str, Any] = {
        "skills": _merge_skills(content.skills, normalizer),
        "tech_stack": normalizer.normalize_many(content.tech_stack),
    }
    if content.total_experience_years is None:
        updates["total_experience_years"] = estimate_experience_years(
            content.experience, date.today()
        )
    for field, prefix in ID_PREFIXES.items():
        items = getattr(content, field)
        updates[field] = [
            item.model_copy(update={"id": item.id or f"{prefix}-{index + 1}"})
            for index, item in enumerate(items)
        ]
    return content.model_copy(update=updates)


def match_text(profile: ProfileContent, preferences: Preferences) -> str:
    parts = [
        profile.headline or "",
        profile.summary or "",
        " ".join(profile.roles + preferences.target_roles),
        " ".join(s.name for s in profile.skills),
        " ".join(profile.tech_stack + profile.domains),
        " ".join(f"{e.title} {' '.join(e.technologies)}" for e in profile.experience),
    ]
    return "\n".join(p for p in parts if p)


class CandidateService:
    def __init__(
        self,
        profiles: VersionedRepository,
        preferences: VersionedRepository,
        drafts: DraftsRepository,
        skills: SkillsService,
        documents: DocumentsPort,
        ai: AIPort,
        similarity: SimilarityPort,
        events: EventBus,
        seed_dir: Path,
        completeness_file: str,
        profile_text_max_chars: int,
    ) -> None:
        self._profiles = profiles
        self._preferences = preferences
        self._drafts = drafts
        self._skills = skills
        self._documents = documents
        self._ai = ai
        self._similarity = similarity
        self._events = events
        self._rules = TypeAdapter(list[CompletenessRule]).validate_python(
            json.loads((seed_dir / completeness_file).read_text("utf-8"))
        )
        self._max_chars = profile_text_max_chars

    async def extract(self, user_id: str, document_id: str | None) -> ProfileDraft:
        if document_id is None:
            latest = await self._documents.latest_of_kind(user_id, DocumentKind.CV)
            if latest is None:
                raise NotFoundError("Upload a CV first", code="no_cv")
            document_id = latest.id
        parsed = await self._documents.get_parsed(user_id, document_id)
        if len(parsed.text.strip()) < 50:
            raise ValidationAppError("Not enough text could be read from this CV", code="cv_empty")
        result = await self._ai.run(
            feature="cv_parse",
            user_id=user_id,
            prompt_key="cv_parse",
            variables={
                "cv_text": parsed.text[: self._max_chars],
                "today": date.today().isoformat(),
            },
            output=ProfileContent,
            cache_key={"document": document_id},
        )
        if result.data is None:
            raise ValidationAppError("The CV could not be parsed", code="cv_parse_failed")
        content = prepare_content(result.data, self._skills)
        await self._drafts.put(user_id, content.model_dump(mode="json"), document_id)
        return ProfileDraft(content=content, source_document_id=document_id)

    async def draft(self, user_id: str) -> ProfileDraft | None:
        doc = await self._drafts.get(user_id)
        return ProfileDraft.model_validate(doc) if doc else None

    async def discard_draft(self, user_id: str) -> None:
        await self._drafts.delete(user_id)

    async def current(self, user_id: str) -> ProfileVersion | None:
        doc = await self._profiles.current(user_id)
        return _profile_version(doc) if doc else None

    async def save(
        self, user_id: str, content: ProfileContent, source_document_id: str | None
    ) -> ProfileVersion:
        draft = await self._drafts.get(user_id)
        source = "user"
        if draft and source_document_id and draft.get("source_document_id") == source_document_id:
            source = "ai_reviewed"
        doc = await self._profiles.add_version(
            user_id,
            {
                "source": source,
                "source_document_id": source_document_id,
                "content": prepare_content(content, self._skills).model_dump(mode="json"),
            },
        )
        await self._drafts.delete(user_id)
        version = _profile_version(doc)
        await self._after_change(user_id)
        await self._events.publish(PROFILE_UPDATED, user_id=user_id, version=version.version)
        return version

    async def versions(self, user_id: str) -> list[VersionSummary]:
        return [VersionSummary.model_validate(d) for d in await self._profiles.versions(user_id)]

    async def get_version(self, user_id: str, version: int) -> ProfileVersion:
        return _profile_version(await self._profiles.get_version(user_id, version))

    async def restore(self, user_id: str, version: int) -> ProfileVersion:
        old = await self.get_version(user_id, version)
        return await self.save(user_id, old.content, old.source_document_id)

    async def current_preferences(self, user_id: str) -> PreferencesVersion | None:
        doc = await self._preferences.current(user_id)
        return _preferences_version(doc) if doc else None

    async def save_preferences(self, user_id: str, content: Preferences) -> PreferencesVersion:
        doc = await self._preferences.add_version(
            user_id, {"content": content.model_dump(mode="json")}
        )
        await self._after_change(user_id)
        return _preferences_version(doc)

    async def _after_change(self, user_id: str) -> None:
        context = await self.context(user_id)
        if context:
            await self._similarity.queue_texts([context.match_text])

    async def context(self, user_id: str) -> CandidateContext | None:
        profile = await self.current(user_id)
        if profile is None:
            return None
        prefs = await self.current_preferences(user_id)
        preferences = prefs.content if prefs else Preferences()
        ai_text = json.dumps(
            {
                "profile": profile.content.model_dump(mode="json", exclude_none=True),
                "preferences": preferences.model_dump(mode="json", exclude_none=True),
            },
            ensure_ascii=False,
        )[: self._max_chars]
        return CandidateContext(
            user_id=user_id,
            profile=profile.content,
            profile_version=profile.version,
            preferences=preferences,
            preferences_version=prefs.version if prefs else 0,
            ai_text=ai_text,
            match_text=match_text(profile.content, preferences),
        )

    async def completeness_detail(self, user_id: str) -> Completeness:
        profile = await self.current(user_id)
        prefs = await self.current_preferences(user_id)
        sources = {
            "profile": profile.content if profile else None,
            "preferences": prefs.content if prefs else None,
        }
        total = sum(rule.weight for rule in self._rules) or 1
        earned, missing = 0, []
        for rule in self._rules:
            source = sources.get(rule.source)
            names = rule.fields or ([rule.field] if rule.field else [])
            values = [getattr(source, name, None) for name in names] if source else []
            if rule.min_items is not None:
                ok = any(isinstance(v, list) and len(v) >= rule.min_items for v in values)
            else:
                ok = any(v not in (None, "", []) for v in values)
            if ok:
                earned += rule.weight
            else:
                missing.append(rule.key)
        return Completeness(score=round(earned * 100 / total), missing=missing)

    async def completeness(self, user_id: str) -> int:
        return (await self.completeness_detail(user_id)).score


def _profile_version(doc: dict[str, Any]) -> ProfileVersion:
    return ProfileVersion.model_validate({**doc, "id": str(doc["_id"])})


def _preferences_version(doc: dict[str, Any]) -> PreferencesVersion:
    return PreferencesVersion.model_validate({**doc, "id": str(doc["_id"])})
