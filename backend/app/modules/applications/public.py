from datetime import datetime
from enum import Enum
from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.core.pagination import Page, PageParams


class ApplicationStatus(str, Enum):
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    REJECTED = "rejected"


class Channel(str, Enum):
    LINK = "link"
    EMAIL = "email"
    OTHER = "other"


class JobSnapshot(BaseModel):
    title: str
    company: str
    location: str | None = None
    url: str | None = None
    work_mode: str | None = None
    salary: str | None = None
    description: str | None = None


class TimelineEvent(BaseModel):
    at: datetime
    kind: str
    status: ApplicationStatus | None = None
    note: str | None = None
    data: dict[str, Any] = {}


class Note(BaseModel):
    id: str
    text: str
    created_at: datetime


class ApplicationView(BaseModel):
    id: str
    job_id: str | None
    job: JobSnapshot
    platform: str
    channel: Channel
    status: ApplicationStatus
    match_score: int | None
    cv_document_id: str | None
    cover_letter_document_id: str | None
    email_ids: list[str]
    notes: list[Note]
    timeline: list[TimelineEvent]
    applied_at: datetime | None
    last_reply_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ReminderKind(str, Enum):
    FOLLOW_UP = "follow_up"
    INTERVIEW = "interview"
    CUSTOM = "custom"


class ReminderStatus(str, Enum):
    PENDING = "pending"
    DONE = "done"
    DISMISSED = "dismissed"


class ReminderView(BaseModel):
    id: str
    application_id: str | None
    kind: ReminderKind
    title: str
    due_at: datetime
    status: ReminderStatus
    notified_at: datetime | None
    job_title: str | None = None
    company: str | None = None


class ReminderInput(BaseModel):
    kind: ReminderKind = ReminderKind.CUSTOM
    title: str = Field(min_length=1, max_length=200)
    due_at: datetime


class ApplicationsPort(Protocol):
    async def get(self, user_id: str, application_id: str) -> ApplicationView: ...

    async def search(
        self, user_id: str, statuses: list[ApplicationStatus], text: str | None, params: PageParams
    ) -> Page[ApplicationView]: ...

    async def set_status(
        self,
        user_id: str,
        application_id: str,
        status: ApplicationStatus,
        note: str | None,
        at: datetime | None,
    ) -> ApplicationView: ...

    async def add_note(self, user_id: str, application_id: str, text: str) -> ApplicationView: ...

    async def create_from_snapshot(
        self,
        user_id: str,
        job: JobSnapshot,
        platform: str,
        channel: Channel,
        status: ApplicationStatus,
        note: str | None,
        cv_document_id: str | None,
    ) -> ApplicationView: ...

    async def attach(
        self, user_id: str, application_id: str, field: str, value: str, event: str
    ) -> ApplicationView: ...

    async def record_event(
        self, user_id: str, application_id: str, kind: str, note: str | None, data: dict[str, Any]
    ) -> None: ...

    async def mark_reply(self, user_id: str, application_id: str, at: datetime) -> None: ...

    async def counts_by_status(self, user_id: str | None) -> dict[str, int]: ...

    async def due_reminders(self, before: datetime) -> list[tuple[str, ReminderView]]: ...

    async def mark_notified(self, reminder_id: str) -> None: ...

    async def dismiss_follow_ups(self, user_id: str, application_id: str) -> None: ...

    async def add_reminder(
        self, user_id: str, application_id: str | None, data: ReminderInput
    ) -> ReminderView: ...

    async def reminders(
        self, user_id: str, status: ReminderStatus | None, application_id: str | None
    ) -> list[ReminderView]: ...

    async def recent_activity(self, user_id: str, limit: int) -> list[dict[str, Any]]: ...

    async def emails_sent_since(self, since: datetime) -> int: ...
