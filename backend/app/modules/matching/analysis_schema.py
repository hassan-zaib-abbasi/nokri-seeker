from enum import Enum

from pydantic import BaseModel, Field


class Verdict(str, Enum):
    APPLY = "apply"
    CONSIDER = "consider"
    SKIP = "skip"


class RequiredSkill(BaseModel):
    name: str
    years: float | None = None


class JobAnalysis(BaseModel):
    """AI breakdown of a job against the candidate. Cached per job + profile version."""

    summary: str = Field(description="Two or three sentences on what the role really is")
    seniority: str | None = Field(
        default=None, description="intern/junior/mid/senior/lead/principal/manager/executive"
    )
    min_years: float | None = Field(
        default=None, description="Minimum years of experience the job asks for"
    )
    must_have: list[RequiredSkill] = Field(description="Hard requirements, canonical skill names")
    nice_to_have: list[RequiredSkill] = Field(description="Preferred / bonus skills")
    responsibilities: list[str]
    red_flags: list[str] = Field(
        description="Concerns: vague pay, unrealistic scope, unpaid trials, etc."
    )
    verdict: Verdict
    verdict_reasons: list[str] = Field(
        description="Why apply / consider / skip, referencing the candidate's real profile"
    )
    talking_points: list[str] = Field(
        description="Strengths from the candidate's profile worth highlighting"
    )
