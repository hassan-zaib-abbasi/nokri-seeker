import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar

from pydantic import BaseModel

from app.core.registry import Registry
from app.modules.candidate.public import SENIORITY_ORDER, CandidateContext
from app.modules.jobs.public import JobView, WorkMode
from app.modules.matching.analysis_schema import JobAnalysis

YEARS_PATTERN = re.compile(
    r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years|yrs|year)", re.IGNORECASE
)
SENIORITY_WORDS = {
    "intern": "intern",
    "internship": "intern",
    "junior": "junior",
    "jr": "junior",
    "graduate": "junior",
    "entry": "junior",
    "mid": "mid",
    "intermediate": "mid",
    "senior": "senior",
    "sr": "senior",
    "lead": "lead",
    "staff": "lead",
    "principal": "principal",
    "head": "manager",
    "manager": "manager",
    "director": "executive",
    "vp": "executive",
    "chief": "executive",
}
PERIODS_PER_MONTH = {"year": 1 / 12, "month": 1.0, "week": 4.33, "day": 21.7, "hour": 173.0}


class ComponentScore(BaseModel):
    key: str
    value: float | None
    details: dict[str, Any] = {}


@dataclass
class MatchContext:
    candidate: CandidateContext
    semantic: dict[str, float]
    analyses: dict[str, JobAnalysis]
    settings: dict[str, Any]
    usd_to_pkr: float
    candidate_skills: set[str] = field(default_factory=set)


class ScoringComponent(ABC):
    """One explainable signal in [0, 1]; None means "not applicable to this job"."""

    key: ClassVar[str]

    @abstractmethod
    def score(self, job: JobView, ctx: MatchContext) -> ComponentScore: ...


scoring_components: Registry[type[ScoringComponent]] = Registry("scoring component")


@scoring_components.register("semantic")
class SemanticComponent(ScoringComponent):
    key = "semantic"

    def score(self, job: JobView, ctx: MatchContext) -> ComponentScore:
        value = ctx.semantic.get(job.id)
        return ComponentScore(key=self.key, value=value, details={"similarity": value})


def _required_skills(job: JobView, analysis: JobAnalysis | None) -> tuple[list[str], list[str]]:
    if analysis and (analysis.must_have or analysis.nice_to_have):
        return [s.name for s in analysis.must_have], [s.name for s in analysis.nice_to_have]
    return job.skills, []


@scoring_components.register("skills")
class SkillsComponent(ScoringComponent):
    """Weighted coverage of the job's skills, pulled toward a prior when few skills are known."""

    key = "skills"

    def score(self, job: JobView, ctx: MatchContext) -> ComponentScore:
        must, nice = _required_skills(job, ctx.analyses.get(job.id))
        if not must and not nice:
            return ComponentScore(key=self.key, value=None, details={"matched": [], "missing": []})
        have = ctx.candidate_skills
        weight = float(ctx.settings["matching.must_have_weight"])
        prior = ctx.settings["matching.skills_prior"]
        matched = [s for s in must + nice if s.lower() in have]
        missing_must = [s for s in must if s.lower() not in have]
        missing_nice = [s for s in nice if s.lower() not in have]
        total = weight * len(must) + len(nice)
        earned = weight * (len(must) - len(missing_must)) + (len(nice) - len(missing_nice))
        k = float(prior["weight"])
        value = (earned + k * float(prior["value"])) / (total + k)
        return ComponentScore(
            key=self.key,
            value=value,
            details={"matched": matched, "missing": missing_must, "missing_nice": missing_nice},
        )


def _title_words(text: str, stopwords: set[str]) -> set[str]:
    return {
        w for w in re.findall(r"[a-z0-9+#.]+", text.lower().replace("-", " ")) if w not in stopwords
    }


@scoring_components.register("role")
class RoleComponent(ScoringComponent):
    """Does the job title describe a role the candidate does or wants? Generic words are ignored."""

    key = "role"

    def score(self, job: JobView, ctx: MatchContext) -> ComponentScore:
        stopwords = {w.lower() for w in ctx.settings["matching.title_stopwords"]}
        profile, prefs = ctx.candidate.profile, ctx.candidate.preferences
        roles = [
            *prefs.target_roles,
            *profile.roles,
            *([profile.headline] if profile.headline else []),
        ]
        job_words = _title_words(job.title, stopwords)
        best, best_role = 0.0, None
        for role in roles:
            words = _title_words(role, stopwords)
            if not words:
                continue
            overlap = len(words & job_words) / len(words)
            if overlap > best:
                best, best_role = overlap, role
        if not roles:
            return ComponentScore(key=self.key, value=None, details={})
        return ComponentScore(key=self.key, value=best, details={"closest_role": best_role})


def required_years(job: JobView, analysis: JobAnalysis | None) -> float | None:
    if analysis and analysis.min_years is not None:
        return analysis.min_years
    found = [
        int(m.group(1))
        for m in YEARS_PATTERN.finditer(job.description[:6000])
        if int(m.group(1)) <= 20
    ]
    return float(min(found)) if found else None


def job_seniority(job: JobView, analysis: JobAnalysis | None) -> str | None:
    if analysis and analysis.seniority in SENIORITY_ORDER:
        return analysis.seniority
    for word in re.findall(r"[a-z]+", job.title.lower()):
        if word in SENIORITY_WORDS:
            return SENIORITY_WORDS[word]
    return None


@scoring_components.register("experience")
class ExperienceComponent(ScoringComponent):
    key = "experience"

    def score(self, job: JobView, ctx: MatchContext) -> ComponentScore:
        analysis = ctx.analyses.get(job.id)
        profile = ctx.candidate.profile
        have = profile.relevant_experience_years or profile.total_experience_years
        need = required_years(job, analysis)
        level = job_seniority(job, analysis)
        mine = profile.seniority.value if profile.seniority else None
        parts: list[float] = []
        if need is not None and have is not None:
            parts.append(1.0 if have >= need else max(0.0, have / need))
        if level and mine:
            gap = SENIORITY_ORDER.index(mine) - SENIORITY_ORDER.index(level)
            parts.append(1.0 if gap >= 0 else max(0.0, 1 + gap * 0.35))
        return ComponentScore(
            key=self.key,
            value=sum(parts) / len(parts) if parts else None,
            details={
                "required_years": need,
                "candidate_years": have,
                "job_seniority": level,
                "candidate_seniority": mine,
            },
        )


def _monthly_usd(
    amount: float | None, currency: str | None, period: str | None, usd_to_pkr: float
) -> float | None:
    if amount is None:
        return None
    per_month = amount * PERIODS_PER_MONTH.get((period or "year").lower(), 1 / 12)
    if (currency or "USD").upper() == "PKR":
        return per_month / usd_to_pkr
    return per_month if (currency or "USD").upper() == "USD" else None


@scoring_components.register("preferences")
class PreferencesComponent(ScoringComponent):
    key = "preferences"

    def score(self, job: JobView, ctx: MatchContext) -> ComponentScore:
        prefs = ctx.candidate.preferences
        parts: list[float] = []
        details: dict[str, Any] = {}
        wanted_modes = {m.value for m in prefs.work_modes}
        if wanted_modes and job.work_mode is not WorkMode.UNKNOWN:
            ok = job.work_mode.value in wanted_modes
            parts.append(1.0 if ok else 0.0)
            details["work_mode_ok"] = ok
        if prefs.locations and job.work_mode is not WorkMode.REMOTE and job.location:
            ok = any(loc.lower() in job.location.lower() for loc in prefs.locations)
            parts.append(1.0 if ok or prefs.open_to_relocation else 0.0)
            details["location_ok"] = ok
        expected = prefs.salary_min_usd or (
            prefs.salary_min_pkr / ctx.usd_to_pkr if prefs.salary_min_pkr else None
        )
        offered = _monthly_usd(
            job.salary_max or job.salary_min, job.salary_currency, job.salary_period, ctx.usd_to_pkr
        )
        if expected and offered:
            parts.append(min(1.0, offered / expected))
            details.update(
                {
                    "salary_ok": offered >= expected,
                    "offered_usd_month": round(offered),
                    "expected_usd_month": round(expected),
                }
            )
        text = f"{job.title} {job.description}".lower()
        breakers = [d for d in prefs.deal_breakers if d.strip() and d.lower() in text]
        details["deal_breakers"] = breakers
        return ComponentScore(
            key=self.key, value=sum(parts) / len(parts) if parts else None, details=details
        )


class MatchStrategy(ABC):
    @abstractmethod
    def combine(
        self, components: list[ComponentScore], weights: dict[str, float]
    ) -> float | None: ...


match_strategies: Registry[type[MatchStrategy]] = Registry("match strategy")


@match_strategies.register("weighted")
class WeightedStrategy(MatchStrategy):
    """Weighted mean over applicable components; weights of n/a components are redistributed."""

    def combine(self, components: list[ComponentScore], weights: dict[str, float]) -> float | None:
        usable = [(c.value, weights.get(c.key, 0.0)) for c in components if c.value is not None]
        total = sum(w for _, w in usable)
        return sum(v * w for v, w in usable) / total if total else None


@match_strategies.register("skills_gate")
class SkillsGateStrategy(WeightedStrategy):
    """Like weighted, but missing most must-have skills caps the score at the skills score."""

    def combine(self, components: list[ComponentScore], weights: dict[str, float]) -> float | None:
        base = super().combine(components, weights)
        skills = next(
            (c.value for c in components if c.key == "skills" and c.value is not None), None
        )
        return (
            min(base, skills) if base is not None and skills is not None and skills < 0.5 else base
        )
