from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from pydantic import BaseModel

from app.modules.candidate.profile_schema import (
    SENIORITY_ORDER,
    Preferences,
    ProfileContent,
    SkillCategory,
)

__all__ = ["SENIORITY_ORDER", "Preferences", "ProfileContent", "SkillCategory"]


class ProfileVersion(BaseModel):
    id: str
    version: int
    is_current: bool
    source: str
    source_document_id: str | None
    content: ProfileContent
    created_at: datetime


class PreferencesVersion(BaseModel):
    id: str
    version: int
    is_current: bool
    content: Preferences
    created_at: datetime


@dataclass(frozen=True)
class CandidateContext:
    """What every AI feature and scorer reads: the user-approved profile plus preferences."""

    user_id: str
    profile: ProfileContent
    profile_version: int
    preferences: Preferences
    preferences_version: int
    ai_text: str
    match_text: str


class CandidatePort(Protocol):
    async def context(self, user_id: str) -> CandidateContext | None: ...

    async def completeness(self, user_id: str) -> int: ...


class SkillsPort(Protocol):
    def normalize(self, name: str) -> tuple[str, SkillCategory | None]: ...

    def normalize_many(self, names: list[str]) -> list[str]: ...

    def find_in_text(self, text: str) -> list[str]: ...
