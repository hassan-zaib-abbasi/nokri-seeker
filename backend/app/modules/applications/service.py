import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from pydantic import BaseModel, Field

from app.core.clock import utcnow
from app.core.errors import ConflictError, ValidationAppError
from app.core.pagination import Page, PageParams
from app.modules.applications.public import (
    ApplicationStatus,
    ApplicationView,
    Channel,
    JobSnapshot,
    ReminderInput,
    ReminderKind,
    ReminderStatus,
    ReminderView,
)
from app.modules.applications.repository import ApplicationsRepository
from app.modules.audit.public import AuditPort, AuditRecord
from app.modules.documents.public import TemplateKind, TemplatesPort
from app.modules.jobs.public import JobsPort, JobView
from app.modules.matching.public import MatchingPort
from app.modules.system_settings.public import SystemSettingsPort

ATTACHABLE = frozenset({"cv_document_id", "cover_letter_document_id"})


class CreateApplication(BaseModel):
    job_id: str | None = None
    job: JobSnapshot | None = None
    platform: str | None = Field(default=None, max_length=80)
    channel: Channel = Channel.LINK
    status: ApplicationStatus = ApplicationStatus.APPLIED
    note: str | None = Field(default=None, max_length=4000)


class UpdateApplication(BaseModel):
    job: JobSnapshot | None = None
    platform: str | None = Field(default=None, max_length=80)
    channel: Channel | None = None
    cv_document_id: str | None = None
    cover_letter_document_id: str | None = None


def _snapshot(job: JobView) -> JobSnapshot:
    salary = None
    if job.salary_min or job.salary_max:
        salary = " ".join(
            str(p)
            for p in (job.salary_currency, job.salary_min, "-", job.salary_max, job.salary_period)
            if p
        )
    return JobSnapshot(
        title=job.title,
        company=job.company,
        location=job.location,
        url=job.url,
        work_mode=job.work_mode.value,
        salary=salary,
        description=job.description[:8000],
    )


DateSpan = tuple[date | None, date | None]


def _bounds(applied: DateSpan | None) -> tuple[datetime | None, datetime | None]:
    """Turn an inclusive (from, to) day range into UTC datetime bounds [start, end)."""
    if not applied:
        return None, None
    first, last = applied
    start = datetime.combine(first, time.min, tzinfo=timezone.utc) if first else None
    end = (
        datetime.combine(last + timedelta(days=1), time.min, tzinfo=timezone.utc) if last else None
    )
    return start, end


def _view(doc: dict[str, Any]) -> ApplicationView:
    return ApplicationView.model_validate(
        {
            **doc,
            "id": str(doc["_id"]),
            "email_ids": doc.get("email_ids", []),
            "last_reply_at": doc.get("last_reply_at"),
        }
    )


def _reminder(doc: dict[str, Any], app: dict[str, Any] | None = None) -> ReminderView:
    job = (app or {}).get("job", {})
    return ReminderView.model_validate(
        {**doc, "id": str(doc["_id"]), "job_title": job.get("title"), "company": job.get("company")}
    )


class ApplicationsService:
    def __init__(
        self,
        repository: ApplicationsRepository,
        jobs: JobsPort,
        matching: MatchingPort,
        settings: SystemSettingsPort,
        templates: TemplatesPort,
        audit: AuditPort,
    ) -> None:
        self._repository = repository
        self._audit = audit
        self._jobs = jobs
        self._matching = matching
        self._settings = settings
        self._templates = templates

    async def create(self, user_id: str, data: CreateApplication) -> ApplicationView:
        now = utcnow()
        snapshot = data.job
        platform = data.platform
        score = None
        if data.job_id:
            existing = await self._repository.find_by_job(user_id, data.job_id)
            if existing:
                raise ConflictError(
                    "You already track this job",
                    code="application_exists",
                    details={"application_id": str(existing["_id"])},
                )
            job = await self._jobs.get(user_id, data.job_id)
            snapshot = snapshot or _snapshot(job)
            platform = platform or (job.sources[0].source if job.sources else None)
            scores, _ = await self._matching.score(user_id, [job])
            score = scores[job.id].score if job.id in scores else None
        if snapshot is None:
            raise ValidationAppError("Provide a job or job details", code="job_required")
        timeline = [{"at": now, "kind": "status", "status": data.status.value, "note": data.note}]
        doc = await self._repository.insert(
            {
                "user_id": user_id,
                "job_id": data.job_id,
                "job": snapshot.model_dump(),
                "platform": platform or "other",
                "channel": data.channel.value,
                "status": data.status.value,
                "match_score": score,
                "cv_document_id": None,
                "cover_letter_document_id": None,
                "email_ids": [],
                "notes": (
                    [{"id": uuid.uuid4().hex, "text": data.note, "created_at": now}]
                    if data.note
                    else []
                ),
                "timeline": timeline,
                "applied_at": now if data.status is ApplicationStatus.APPLIED else None,
                "last_reply_at": None,
                "created_at": now,
                "updated_at": now,
            }
        )
        if data.status is ApplicationStatus.APPLIED:
            await self._schedule_follow_up(user_id, str(doc["_id"]), snapshot, now)
        await self._log(
            user_id,
            "application.created",
            str(doc["_id"]),
            {
                "title": snapshot.title,
                "company": snapshot.company,
                "status": data.status.value,
                "platform": doc["platform"],
            },
        )
        return _view(doc)

    async def _log(
        self, user_id: str, action: str, application_id: str, changes: dict[str, Any]
    ) -> None:
        await self._audit.record_quietly(
            AuditRecord(
                actor_id=user_id,
                action=action,
                target_type="application",
                target_id=application_id,
                changes=changes,
            )
        )

    async def create_from_snapshot(
        self,
        user_id: str,
        job: JobSnapshot,
        platform: str,
        channel: Channel,
        status: ApplicationStatus,
        note: str | None,
        cv_document_id: str | None,
    ) -> ApplicationView:
        """Entry point for other modules (automation) that applied outside the job catalogue."""
        view = await self.create(
            user_id,
            CreateApplication(
                job=job, platform=platform, channel=channel, status=status, note=note
            ),
        )
        if cv_document_id:
            view = await self.attach(
                user_id, view.id, "cv_document_id", cv_document_id, "cv_attached"
            )
        return view

    async def _schedule_follow_up(
        self, user_id: str, application_id: str, job: JobSnapshot, applied_at: datetime
    ) -> None:
        days = int(await self._settings.get("applications.follow_up_days"))
        await self.add_reminder(
            user_id,
            application_id,
            ReminderInput(
                kind=ReminderKind.FOLLOW_UP,
                title=f"Follow up: {job.title} at {job.company}",
                due_at=applied_at + timedelta(days=days),
            ),
        )

    async def get(self, user_id: str, application_id: str) -> ApplicationView:
        return _view(await self._repository.get(user_id, application_id))

    async def search(
        self,
        user_id: str,
        statuses: list[ApplicationStatus],
        text: str | None,
        params: PageParams,
        platforms: list[str] | None = None,
        applied: DateSpan | None = None,
    ) -> Page[ApplicationView]:
        start, end = _bounds(applied)
        docs, total = await self._repository.search(
            user_id, [s.value for s in statuses], text, params, platforms, start, end
        )
        return Page(
            items=[_view(d) for d in docs],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    async def platforms(self, user_id: str) -> dict[str, int]:
        return await self._repository.counts_by_platform(user_id)

    async def board(
        self,
        user_id: str,
        text: str | None,
        platforms: list[str] | None = None,
        applied: DateSpan | None = None,
    ) -> dict[str, list[ApplicationView]]:
        start, end = _bounds(applied)
        docs, _ = await self._repository.search(user_id, [], text, None, platforms, start, end)
        board: dict[str, list[ApplicationView]] = {s.value: [] for s in ApplicationStatus}
        for doc in docs:
            board[doc["status"]].append(_view(doc))
        return board

    async def update(
        self, user_id: str, application_id: str, data: UpdateApplication
    ) -> ApplicationView:
        changes = data.model_dump(exclude_none=True, mode="json")
        doc = await self._repository.update(user_id, application_id, changes)
        if "cv_document_id" in changes:
            await self._log(
                user_id,
                "application.cv_set",
                application_id,
                {
                    "title": doc["job"].get("title"),
                    "company": doc["job"].get("company"),
                    "cv_document_id": changes["cv_document_id"],
                },
            )
        return _view(doc)

    async def set_status(
        self,
        user_id: str,
        application_id: str,
        status: ApplicationStatus,
        note: str | None,
        at: datetime | None,
    ) -> ApplicationView:
        current = await self._repository.get(user_id, application_id)
        when = at or utcnow()
        changes: dict[str, Any] = {"status": status.value}
        if status is ApplicationStatus.APPLIED and not current.get("applied_at"):
            changes["applied_at"] = when
        doc = await self._repository.update(
            user_id,
            application_id,
            changes,
            push={"timeline": {"at": when, "kind": "status", "status": status.value, "note": note}},
        )
        if status is ApplicationStatus.APPLIED and not current.get("applied_at"):
            await self._schedule_follow_up(
                user_id, application_id, JobSnapshot.model_validate(doc["job"]), when
            )
        if status in (
            ApplicationStatus.REJECTED,
            ApplicationStatus.OFFER,
            ApplicationStatus.INTERVIEWING,
        ):
            await self._repository.dismiss_pending(
                user_id, application_id, ReminderKind.FOLLOW_UP.value
            )
        await self._log(
            user_id,
            "application.status_changed",
            application_id,
            {
                "title": doc["job"].get("title"),
                "company": doc["job"].get("company"),
                "from": current.get("status"),
                "to": status.value,
            },
        )
        return _view(doc)

    async def add_note(self, user_id: str, application_id: str, text: str) -> ApplicationView:
        now = utcnow()
        doc = await self._repository.update(
            user_id,
            application_id,
            {},
            push={"notes": {"id": uuid.uuid4().hex, "text": text, "created_at": now}},
        )
        return _view(doc)

    async def delete_note(self, user_id: str, application_id: str, note_id: str) -> ApplicationView:
        return _view(await self._repository.pull_note(user_id, application_id, note_id))

    async def delete(self, user_id: str, application_id: str) -> None:
        current = await self._repository.get(user_id, application_id)
        await self._repository.delete(user_id, application_id)
        await self._log(
            user_id,
            "application.deleted",
            application_id,
            {"title": current["job"].get("title"), "company": current["job"].get("company")},
        )

    async def attach(
        self, user_id: str, application_id: str, field: str, value: str, event: str
    ) -> ApplicationView:
        if field not in ATTACHABLE and field != "email_ids":
            raise ValidationAppError("Unknown attachment field")
        now = utcnow()
        if field == "email_ids":
            doc = await self._repository.update(
                user_id,
                application_id,
                {},
                push={
                    "email_ids": value,
                    "timeline": {"at": now, "kind": event, "status": None, "note": None},
                },
            )
        else:
            doc = await self._repository.update(
                user_id,
                application_id,
                {field: value},
                push={
                    "timeline": {
                        "at": now,
                        "kind": event,
                        "status": None,
                        "note": None,
                        "data": {field: value},
                    },
                },
            )
        return _view(doc)

    async def record_event(
        self, user_id: str, application_id: str, kind: str, note: str | None, data: dict[str, Any]
    ) -> None:
        await self._repository.update(
            user_id,
            application_id,
            {},
            push={
                "timeline": {
                    "at": utcnow(),
                    "kind": kind,
                    "status": None,
                    "note": note,
                    "data": data,
                },
            },
        )

    async def mark_reply(self, user_id: str, application_id: str, at: datetime) -> None:
        await self._repository.update(
            user_id,
            application_id,
            {"last_reply_at": at},
            push={
                "timeline": {"at": at, "kind": "reply_received", "status": None, "note": None},
            },
        )
        await self.dismiss_follow_ups(user_id, application_id)

    async def dismiss_follow_ups(self, user_id: str, application_id: str) -> None:
        await self._repository.dismiss_pending(
            user_id, application_id, ReminderKind.FOLLOW_UP.value
        )

    async def counts_by_status(self, user_id: str | None) -> dict[str, int]:
        counts = await self._repository.counts_by_status(user_id)
        return {s.value: counts.get(s.value, 0) for s in ApplicationStatus}

    async def recent_activity(self, user_id: str, limit: int) -> list[dict[str, Any]]:
        return [
            {
                "application_id": r["application_id"],
                "job_title": r["job"]["title"],
                "company": r["job"]["company"],
                **r["event"],
            }
            for r in await self._repository.recent_events(user_id, limit)
        ]

    async def add_reminder(
        self, user_id: str, application_id: str | None, data: ReminderInput
    ) -> ReminderView:
        if application_id:
            await self._repository.get(user_id, application_id)
        doc = await self._repository.insert_reminder(
            {
                "user_id": user_id,
                "application_id": application_id,
                "kind": data.kind.value,
                "title": data.title,
                "due_at": data.due_at,
                "status": ReminderStatus.PENDING.value,
                "notified_at": None,
                "created_at": utcnow(),
            }
        )
        return _reminder(doc)

    async def reminders(
        self, user_id: str, status: ReminderStatus | None, application_id: str | None
    ) -> list[ReminderView]:
        docs = await self._repository.reminders_for(
            user_id, status.value if status else None, application_id
        )
        apps = await self._repository.applications_by_ids(
            user_id, [d["application_id"] for d in docs if d.get("application_id")]
        )
        return [_reminder(d, apps.get(d.get("application_id") or "")) for d in docs]

    async def update_reminder(
        self, user_id: str, reminder_id: str, status: ReminderStatus | None, due_at: datetime | None
    ) -> ReminderView:
        changes: dict[str, Any] = {}
        if status:
            changes["status"] = status.value
        if due_at:
            changes.update({"due_at": due_at, "notified_at": None})
        return _reminder(await self._repository.update_reminder(user_id, reminder_id, changes))

    async def due_reminders(self, before: datetime) -> list[tuple[str, ReminderView]]:
        docs = await self._repository.due_reminders(before)
        result = []
        for doc in docs:
            apps = await self._repository.applications_by_ids(
                doc["user_id"], [doc.get("application_id") or ""]
            )
            result.append(
                (doc["user_id"], _reminder(doc, apps.get(doc.get("application_id") or "")))
            )
        return result

    async def mark_notified(self, reminder_id: str) -> None:
        await self._repository.mark_notified(reminder_id)

    async def export(
        self, user_id: str, full_name: str, fmt: str, statuses: list[ApplicationStatus]
    ) -> bytes:
        docs, _ = await self._repository.search(user_id, [s.value for s in statuses], None, None)
        counts: dict[str, int] = {}
        rows = []
        for doc in docs:
            counts[doc["status"]] = counts.get(doc["status"], 0) + 1
            rows.append(
                {
                    "job_title": doc["job"]["title"],
                    "company": doc["job"]["company"],
                    "platform": doc["platform"],
                    "status": doc["status"],
                    "match_score": doc.get("match_score"),
                    "applied_at": (
                        doc["applied_at"].strftime("%Y-%m-%d") if doc.get("applied_at") else None
                    ),
                    "cv_name": "attached" if doc.get("cv_document_id") else None,
                }
            )
        context = {
            "user": {"full_name": full_name},
            "generated_at": utcnow().strftime("%Y-%m-%d"),
            "applications": rows,
            "totals": counts,
        }
        return await self._templates.render(None, TemplateKind.APPLICATION_REPORT, fmt, context)

    async def emails_sent_since(self, since: datetime) -> int:
        return await self._repository.count_sent_emails(since)
