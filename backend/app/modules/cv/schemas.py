from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Person(BaseModel):
    full_name: str = ""
    headline: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    links: list[dict[str, str]] = []


class CVRole(BaseModel):
    id: str
    title: str
    company: str
    location: str | None = None
    start: str | None = None
    end: str | None = None
    bullets: list[str] = []


class CVProject(BaseModel):
    id: str
    name: str
    description: str | None = None
    tech: list[str] = []


class SkillGroup(BaseModel):
    category: str
    items: list[str]


class CVEducation(BaseModel):
    degree: str
    institution: str
    start: str | None = None
    end: str | None = None
    details: str | None = None


class CVContent(BaseModel):
    """Exactly what CV templates render: built from the profile or a reviewed tailored draft."""

    person: Person
    summary: str | None = None
    experience: list[CVRole] = []
    projects: list[CVProject] = []
    skills: list[SkillGroup] = []
    education: list[CVEducation] = []
    certifications: list[dict[str, str | None]] = []
    languages: list[dict[str, str | None]] = []


class Paragraph(BaseModel):
    text: str
    sources: list[str] = []


class CoverLetterContent(BaseModel):
    person: Person
    recipient: dict[str, str | None]
    date: str
    greeting: str
    paragraphs: list[str]
    closing: str


class SourcedBullet(BaseModel):
    text: str = Field(description="One CV bullet, rewritten for the job but true to the source")
    sources: list[str] = Field(
        description="Profile ids the bullet is based on, e.g. 'exp-1', 'proj-2', 'achievement-1'"
    )


class TailoredRole(BaseModel):
    experience_id: str = Field(description="The 'id' of the experience entry in the profile")
    bullets: list[SourcedBullet]


class TailoredCVOutput(BaseModel):
    headline: str
    summary: str
    summary_sources: list[str] = Field(description="Profile ids the summary relies on")
    experience: list[TailoredRole] = Field(description="Every profile role, most relevant first")
    skills: list[str] = Field(
        description="Skill names copied from the profile, most relevant first"
    )
    project_ids: list[str] = Field(description="Ids of the profile projects worth showing")
    keywords_used: list[str] = Field(description="Job keywords the CV now covers honestly")
    notes: list[str] = Field(description="Short notes on what was changed and why")


class CoverLetterOutput(BaseModel):
    greeting: str
    paragraphs: list[Paragraph] = Field(description="3-5 paragraphs, each citing profile ids")
    closing: str


class FactCheckClaim(BaseModel):
    text: str = Field(description="The generated sentence or bullet, quoted")
    reason: str = Field(description="Why the profile does not support it")


class FactCheckOutput(BaseModel):
    unsupported: list[FactCheckClaim]


class IssueSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


class GroundingIssue(BaseModel):
    severity: IssueSeverity
    code: str
    message: str
    text: str | None = None
    where: str | None = None


class DraftKind(str, Enum):
    CV = "cv"
    COVER_LETTER = "cover_letter"


class DraftStatus(str, Enum):
    DRAFT = "draft"
    SAVED = "saved"


class JobRef(BaseModel):
    id: str | None = None
    title: str
    company: str


class DraftView(BaseModel):
    id: str
    kind: DraftKind
    status: DraftStatus
    job: JobRef | None
    application_id: str | None
    base: dict[str, object]
    content: dict[str, object]
    issues: list[GroundingIssue]
    notes: list[str]
    keywords_used: list[str]
    profile_version: int
    document_id: str | None
    fact_checked: bool
    round: int = 1
    parent_id: str | None = None
    feedback: list[str] = []
    trusted_facts: list[str] = []
    created_at: datetime
    updated_at: datetime


class ATSCheck(BaseModel):
    key: str
    passed: bool
    score: float
    weight: float
    detail: str


class ATSReport(BaseModel):
    score: int
    checks: list[ATSCheck]
    matched_keywords: list[str]
    missing_keywords: list[str]
    word_count: int
    source: str


class ATSSuggestion(BaseModel):
    section: str = Field(description="CV section the suggestion applies to")
    suggestion: str
    reason: str


class ATSSuggestionsOutput(BaseModel):
    suggestions: list[ATSSuggestion]
    honest_gaps: list[str] = Field(
        description="Job requirements the profile does not show; do not suggest faking them"
    )
