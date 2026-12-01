from enum import Enum

from pydantic import BaseModel, Field


class Proficiency(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class Seniority(str, Enum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    PRINCIPAL = "principal"
    MANAGER = "manager"
    EXECUTIVE = "executive"


SENIORITY_ORDER = [s.value for s in Seniority]


class SkillCategory(str, Enum):
    LANGUAGE = "language"
    FRAMEWORK = "framework"
    DATABASE = "database"
    CLOUD = "cloud"
    TOOL = "tool"
    PRACTICE = "practice"
    DOMAIN = "domain"
    SOFT = "soft"
    OTHER = "other"


class Link(BaseModel):
    label: str
    url: str


class Skill(BaseModel):
    name: str = Field(description="Canonical skill name, e.g. 'Python', 'PostgreSQL'")
    category: SkillCategory
    proficiency: Proficiency | None = None
    years: float | None = Field(
        default=None, description="Years of hands-on use, if stated or inferable"
    )
    evidence: str | None = Field(default=None, description="Short quote or role showing the skill")


class Experience(BaseModel):
    id: str = ""
    title: str
    company: str
    location: str | None = None
    employment_type: str | None = None
    start: str | None = Field(default=None, description="YYYY-MM or YYYY")
    end: str | None = Field(default=None, description="YYYY-MM, YYYY, or null when current")
    current: bool = False
    summary: str | None = None
    achievements: list[str] = []
    technologies: list[str] = []


class Education(BaseModel):
    id: str = ""
    degree: str
    field: str | None = None
    institution: str
    start: str | None = None
    end: str | None = None
    grade: str | None = None


class Certification(BaseModel):
    id: str = ""
    name: str
    issuer: str | None = None
    year: str | None = None


class Project(BaseModel):
    id: str = ""
    name: str
    description: str | None = None
    role: str | None = None
    technologies: list[str] = []
    url: str | None = None
    highlights: list[str] = []


class LanguageSkill(BaseModel):
    name: str
    level: str | None = None


class ProfileContent(BaseModel):
    full_name: str = ""
    headline: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    links: list[Link] = []
    summary: str | None = None
    seniority: Seniority | None = None
    total_experience_years: float | None = None
    relevant_experience_years: float | None = None
    roles: list[str] = Field(default=[], description="Role titles the candidate is qualified for")
    domains: list[str] = Field(default=[], description="Industries / business domains")
    tech_stack: list[str] = []
    skills: list[Skill] = []
    experience: list[Experience] = []
    education: list[Education] = []
    certifications: list[Certification] = []
    projects: list[Project] = []
    achievements: list[str] = []
    languages: list[LanguageSkill] = []


class WorkMode(str, Enum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"


class CompanySize(str, Enum):
    STARTUP = "startup"
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    ENTERPRISE = "enterprise"


class Preferences(BaseModel):
    target_roles: list[str] = []
    seniority: list[Seniority] = []
    work_modes: list[WorkMode] = []
    locations: list[str] = []
    open_to_relocation: bool = False
    salary_min_pkr: int | None = None
    salary_max_pkr: int | None = None
    salary_min_usd: int | None = None
    salary_max_usd: int | None = None
    preferred_timezone: str | None = None
    timezone_overlap_hours: int | None = Field(default=None, ge=0, le=24)
    notice_period_weeks: int | None = Field(default=None, ge=0, le=52)
    company_sizes: list[CompanySize] = []
    industries: list[str] = []
    deal_breakers: list[str] = []
