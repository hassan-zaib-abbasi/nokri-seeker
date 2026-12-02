import asyncio
import re
import tempfile
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, Field

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.container import Container
from app.core.errors import ConflictError, ValidationAppError
from app.core.logging import get_logger
from app.core.pagination import Page, PageParams
from app.core.request_context import set_activity_source
from app.modules.applications.public import (
    ApplicationsPort,
    ApplicationStatus,
    Channel,
    JobSnapshot,
)
from app.modules.audit.public import AuditPort, AuditRecord
from app.modules.automation.models import (
    AutomationRule,
    AutomationRun,
    RunItem,
)
from app.modules.automation.public import (
    ApplyMode,
    ItemDecision,
    RuleView,
    RunItemView,
    RunStatus,
    RunView,
    ScreenerAnswers,
    SettingsView,
)
from app.modules.automation.repository import (
    AppliedRepository,
    RulesRepository,
    RunsRepository,
    SettingsRepository,
)
from app.modules.automation.runner import (
    BoardAccessError,
    BrowserRunner,
    Contact,
    JobCard,
    RunnerProvider,
)
from app.modules.documents.public import DocumentsPort
from app.modules.users.public import UsersPort

logger = get_logger(__name__)
PLATFORM = "indeed"


class RuleInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    enabled: bool = True
    priority: int = Field(default=100, ge=0, le=1000)
    keywords: list[str] = Field(min_length=1, max_length=10)
    skip_keywords: list[str] = Field(default_factory=list, max_length=30)
    location: str = Field(min_length=1, max_length=80)
    radius_km: int = Field(default=25, ge=0, le=200)
    cv_document_id: str | None = None
    salary_floor: int | None = Field(default=None, ge=0)
    max_per_day: int = Field(default=5, ge=1, le=50)
    apply_mode: ApplyMode = ApplyMode.APPROVE_FIRST
    answers: ScreenerAnswers = Field(default_factory=ScreenerAnswers)


class SettingsInput(BaseModel):
    cdp_url: str = Field(min_length=7, max_length=200, pattern=r"^https?://")
    daily_cap: int = Field(default=10, ge=1, le=100)


class StartRun(BaseModel):
    rule_ids: list[str] = Field(default_factory=list)
    dry_run: bool = False


class Decisions(BaseModel):
    approve: list[str] = Field(default_factory=list)
    reject: list[str] = Field(default_factory=list)


def _rule_view(rule: AutomationRule) -> RuleView:
    return RuleView.model_validate(rule.model_dump())


def _item_view(item: RunItem) -> RunItemView:
    return RunItemView.model_validate(item.model_dump())


def _run_view(run: AutomationRun) -> RunView:
    data = run.model_dump(exclude={"items"})
    return RunView.model_validate({**data, "items": [_item_view(i) for i in run.items]})


def _parse_salary(text: str | None) -> int | None:
    if not text:
        return None
    numbers = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]{2,}", text)]
    return max(numbers) if numbers else None


class AutomationService:
    def __init__(
        self,
        rules: RulesRepository,
        runs: RunsRepository,
        settings_repo: SettingsRepository,
        applied: AppliedRepository,
        documents: DocumentsPort,
        applications: ApplicationsPort,
        users: UsersPort,
        provider: RunnerProvider,
        settings: Settings,
        audit: AuditPort,
    ) -> None:
        self._audit = audit
        self._rules = rules
        self._runs = runs
        self._settings_repo = settings_repo
        self._applied = applied
        self._documents = documents
        self._applications = applications
        self._users = users
        self._provider = provider
        self._settings = settings
        self._tasks: dict[str, asyncio.Task[None]] = {}

    # -- settings --------------------------------------------------------------------------

    async def settings_for(self, user_id: str) -> SettingsView:
        stored = await self._settings_repo.for_user(user_id)
        applied_today = await self._applied.count_since(user_id, _start_of_today())
        if stored is None:
            return SettingsView(
                cdp_url=self._settings.AUTOMATION_DEFAULT_CDP_URL,
                daily_cap=10,
                applied_today=applied_today,
                updated_at=None,
            )
        return SettingsView(
            cdp_url=stored.cdp_url,
            daily_cap=stored.daily_cap,
            applied_today=applied_today,
            updated_at=stored.updated_at,
        )

    async def update_settings(self, user_id: str, data: SettingsInput) -> SettingsView:
        await self._settings_repo.upsert(user_id, data.cdp_url, data.daily_cap)
        return await self.settings_for(user_id)

    # -- rules -----------------------------------------------------------------------------

    async def rules(self, user_id: str) -> list[RuleView]:
        return [_rule_view(r) for r in await self._rules.all_for(user_id, only_enabled=False)]

    async def create_rule(self, user_id: str, data: RuleInput) -> RuleView:
        await self._check_cv(user_id, data.cv_document_id)
        now = utcnow()
        rule = await self._rules.insert_owned(
            user_id, {**data.model_dump(mode="json"), "created_at": now, "updated_at": now}
        )
        return _rule_view(rule)

    async def update_rule(self, user_id: str, rule_id: str, data: RuleInput) -> RuleView:
        await self._check_cv(user_id, data.cv_document_id)
        rule = await self._rules.update_owned(
            user_id, rule_id, {**data.model_dump(mode="json"), "updated_at": utcnow()}
        )
        return _rule_view(rule)

    async def delete_rule(self, user_id: str, rule_id: str) -> None:
        await self._rules.delete_owned(user_id, rule_id)

    async def _check_cv(self, user_id: str, document_id: str | None) -> None:
        if document_id:
            await self._documents.get(user_id, document_id)  # raises NotFoundError

    # -- runs ------------------------------------------------------------------------------

    async def start(self, user_id: str, data: StartRun, trigger: str = "manual") -> RunView:
        if not self._settings.AUTOMATION_ENABLED:
            raise ValidationAppError("Automation is disabled on this server", code="automation_off")
        if await self._runs.active_for(user_id):
            raise ConflictError("A run is already in progress", code="run_active")
        rules = await self._rules.all_for(user_id, only_enabled=True)
        if data.rule_ids:
            rules = [r for r in rules if r.id in data.rule_ids]
        if not rules:
            raise ValidationAppError("No enabled rules to run", code="no_rules")
        run = await self._runs.insert_owned(
            user_id,
            {
                "status": RunStatus.QUEUED.value,
                "trigger": trigger,
                "dry_run": data.dry_run,
                "rule_ids": [r.id for r in rules],
                "stats": {
                    "searched": 0,
                    "matched": 0,
                    "applied": 0,
                    "skipped": 0,
                    "pending": 0,
                    "errors": 0,
                },
                "items": [],
                "log": [],
                "error": None,
                "created_at": utcnow(),
                "started_at": None,
                "finished_at": None,
            },
        )
        await self._log(
            user_id,
            "auto_apply.run_started",
            run.id,
            {
                "rules": [r.name for r in rules],
                "dry_run": data.dry_run,
                "trigger": trigger,
            },
        )
        if self._settings.AUTOMATION_RUN_INLINE:
            self._spawn(run.id)
        return _run_view(run)

    async def _log(self, user_id: str, action: str, run_id: str, changes: dict[str, Any]) -> None:
        await self._audit.record_quietly(
            AuditRecord(
                actor_id=user_id,
                action=action,
                target_type="auto_apply_run",
                target_id=run_id,
                changes=changes,
            )
        )

    def _spawn(self, run_id: str) -> None:
        task = asyncio.create_task(self.execute(run_id))
        self._tasks[run_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(run_id, None))

    async def runs(self, user_id: str, params: PageParams) -> Page[RunView]:
        docs, total = await self._runs.recent(user_id, params)
        return Page(
            items=[_run_view(d) for d in docs],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    async def run(self, user_id: str, run_id: str) -> RunView:
        return _run_view(await self._runs.get_owned(user_id, run_id))

    async def cancel(self, user_id: str, run_id: str) -> RunView:
        run = await self._runs.get_owned(user_id, run_id)
        task = self._tasks.get(run_id)
        if task:
            task.cancel()
        if run.status in (RunStatus.QUEUED, RunStatus.RUNNING, RunStatus.AWAITING_APPROVAL):
            run = await self._runs.patch(
                run_id, {"status": RunStatus.CANCELLED.value, "finished_at": utcnow()}
            )
        return _run_view(run)

    async def decide(self, user_id: str, run_id: str, data: Decisions) -> RunView:
        run = await self._runs.get_owned(user_id, run_id)
        if run.status is not RunStatus.AWAITING_APPROVAL:
            raise ValidationAppError("This run is not waiting for approval", code="not_awaiting")
        for item_id in data.reject:
            await self._runs.update_item(run_id, item_id, {"decision": ItemDecision.REJECTED.value})
        for item_id in data.approve:
            await self._runs.update_item(run_id, item_id, {"decision": ItemDecision.APPROVED.value})
        await self._log(
            user_id,
            "auto_apply.decided",
            run_id,
            {"approved": len(data.approve), "rejected": len(data.reject)},
        )
        if data.approve:
            await self._runs.patch(run_id, {"status": RunStatus.QUEUED.value})
            await self._runs.append_log(run_id, f"{len(data.approve)} item(s) approved; applying")
            if self._settings.AUTOMATION_RUN_INLINE:
                self._spawn(run_id)
        else:
            await self._finish(run_id)
        return _run_view(await self._runs.get_owned(user_id, run_id))

    async def applied_since(self, user_id: str, since: datetime) -> int:
        return await self._applied.count_since(user_id, since)

    # -- port helpers (used by the MCP module) -------------------------------------------

    async def start_run(self, user_id: str, rule_ids: list[str], dry_run: bool) -> RunView:
        return await self.start(user_id, StartRun(rule_ids=rule_ids, dry_run=dry_run), "mcp")

    async def recent_runs(self, user_id: str, limit: int) -> list[RunView]:
        page = await self.runs(user_id, PageParams(page=1, page_size=limit))
        return page.items

    async def decide_run(
        self, user_id: str, run_id: str, approve: list[str], reject: list[str]
    ) -> RunView:
        return await self.decide(user_id, run_id, Decisions(approve=approve, reject=reject))

    # -- execution -------------------------------------------------------------------------

    async def process_queue(self, limit: int) -> int:
        """Worker entry point when runs are not executed inline by the API process."""
        count = 0
        for run in await self._runs.queued(limit):
            await self.execute(run.id)
            count += 1
        return count

    async def execute(self, run_id: str) -> None:
        set_activity_source("auto-apply")
        run = await self._runs.get_any(run_id)
        if run.status is not RunStatus.QUEUED:
            return
        await self._runs.patch(
            run_id, {"status": RunStatus.RUNNING.value, "started_at": run.started_at or utcnow()}
        )
        settings = await self._settings_repo.for_user(run.user_id)
        cdp_url = settings.cdp_url if settings else self._settings.AUTOMATION_DEFAULT_CDP_URL
        daily_cap = settings.daily_cap if settings else 10
        runner: BrowserRunner | None = None
        try:
            runner = await self._provider.open(cdp_url)
            await self._runs.append_log(run_id, f"Connected to browser at {cdp_url}")
            contact = await self._contact(run.user_id)
            if any(i.decision is ItemDecision.APPROVED for i in run.items):
                await self._apply_approved(run, runner, contact, daily_cap)
            else:
                await self._search_and_apply(run, runner, contact, daily_cap)
            await self._finish(run_id)
        except asyncio.CancelledError:
            await self._runs.patch(
                run_id, {"status": RunStatus.CANCELLED.value, "finished_at": utcnow()}
            )
            raise
        except Exception as exc:  # the run must always end in a terminal state
            if isinstance(exc, BoardAccessError):
                logger.warning("automation_board_blocked", run_id=run_id, reason=str(exc))
                message = str(exc)
            else:
                logger.exception("automation_run_failed", run_id=run_id)
                message = f"{type(exc).__name__}: {exc}"
            await self._runs.append_log(run_id, f"Run stopped: {message}")
            await self._runs.patch(
                run_id,
                {"status": RunStatus.FAILED.value, "error": message, "finished_at": utcnow()},
            )
        finally:
            if runner is not None:
                try:
                    await runner.close()
                except Exception:
                    logger.warning("automation_runner_close_failed", run_id=run_id)

    async def _finish(self, run_id: str) -> None:
        run = await self._runs.get_any(run_id)
        pending = sum(1 for i in run.items if i.decision is ItemDecision.PENDING)
        status = RunStatus.AWAITING_APPROVAL if pending else RunStatus.COMPLETED
        changes: dict[str, Any] = {"status": status.value, "stats.pending": pending}
        if status is RunStatus.COMPLETED:
            changes["finished_at"] = utcnow()
        await self._runs.patch(run_id, changes)
        await self._runs.append_log(run_id, f"Run {status.value}")

    async def _contact(self, user_id: str) -> Contact:
        user = await self._users.get(user_id)
        return Contact(full_name=user.full_name, email=str(user.email))

    async def _search_and_apply(
        self, run: AutomationRun, runner: BrowserRunner, contact: Contact, daily_cap: int
    ) -> None:
        rules = [
            r
            for r in await self._rules.all_for(run.user_id, only_enabled=True)
            if r.id in run.rule_ids
        ]
        applied_today = await self._applied.count_since(run.user_id, _start_of_today())
        per_run = 0
        for rule in rules:
            await self._runs.append_log(
                run.id,
                f"Rule '{rule.name}': searching {', '.join(rule.keywords)} near {rule.location}",
            )
            cards: list[JobCard] = []
            for keyword in rule.keywords:
                cards.extend(
                    await runner.search(
                        keyword,
                        rule.location,
                        rule.radius_km,
                        self._settings.AUTOMATION_SEARCH_PAGES,
                    )
                )
            unique = {c.external_id: c for c in cards}
            await self._runs.bump_stat(run.id, "searched", len(unique))
            seen = await self._applied.seen_ids(run.user_id, list(unique))
            already = {i.external_id for i in (await self._runs.get_any(run.id)).items}
            applied_for_rule = 0
            for card in unique.values():
                if card.external_id in seen or card.external_id in already:
                    continue
                reason = self._filter(card, rule)
                if reason:
                    await self._add_item(run.id, rule, card, ItemDecision.SKIPPED, reason)
                    continue
                if (
                    applied_for_rule >= rule.max_per_day
                    or applied_today >= daily_cap
                    or per_run >= self._settings.AUTOMATION_MAX_PER_RUN
                ):
                    await self._add_item(
                        run.id, rule, card, ItemDecision.SKIPPED, "Daily cap reached"
                    )
                    continue
                await self._runs.bump_stat(run.id, "matched")
                if rule.apply_mode is ApplyMode.APPROVE_FIRST and not run.dry_run:
                    await self._add_item(
                        run.id, rule, card, ItemDecision.PENDING, "Waiting for your approval"
                    )
                    applied_for_rule += 1
                    per_run += 1
                    continue
                item = await self._add_item(run.id, rule, card, ItemDecision.PENDING, None)
                outcome = await self._apply_item(run, rule, item, card, runner, contact)
                if outcome is ItemDecision.APPLIED:
                    applied_for_rule += 1
                    applied_today += 1
                    per_run += 1

    async def _apply_approved(
        self, run: AutomationRun, runner: BrowserRunner, contact: Contact, daily_cap: int
    ) -> None:
        rules = {r.id: r for r in await self._rules.all_for(run.user_id, only_enabled=False)}
        applied_today = await self._applied.count_since(run.user_id, _start_of_today())
        for item in run.items:
            if item.decision is not ItemDecision.APPROVED:
                continue
            rule = rules.get(item.rule_id)
            if rule is None:
                await self._runs.update_item(
                    run.id,
                    item.id,
                    {"decision": ItemDecision.ERROR.value, "reason": "Rule was deleted"},
                )
                continue
            if applied_today >= daily_cap:
                await self._runs.update_item(
                    run.id,
                    item.id,
                    {"decision": ItemDecision.SKIPPED.value, "reason": "Daily cap reached"},
                )
                continue
            card = JobCard(
                external_id=item.external_id,
                title=item.title,
                company=item.company,
                location=item.location,
                url=item.url,
                salary=item.salary,
                easy_apply=item.easy_apply,
            )
            if (
                await self._apply_item(run, rule, item, card, runner, contact)
                is ItemDecision.APPLIED
            ):
                applied_today += 1

    async def _apply_item(
        self,
        run: AutomationRun,
        rule: AutomationRule,
        item: RunItem,
        card: JobCard,
        runner: BrowserRunner,
        contact: Contact,
    ) -> ItemDecision:
        cv_path: Path | None = None
        tmp: tempfile.TemporaryDirectory[str] | None = None
        try:
            if rule.cv_document_id:
                stored = await self._documents.get_file(run.user_id, rule.cv_document_id)
                tmp = tempfile.TemporaryDirectory()
                cv_path = (
                    Path(tmp.name)
                    / f"{_safe_name(stored.document.name)}.{stored.document.extension}"
                )
                cv_path.write_bytes(stored.data)
            result = await runner.apply(
                card, cv_path, rule.answers, contact, submit=not run.dry_run
            )
        except BoardAccessError:
            raise  # the board blocked the session: stop the whole run, a person must act
        except Exception as exc:
            logger.exception("automation_apply_failed", run_id=run.id, job=card.external_id)
            await self._runs.update_item(
                run.id,
                item.id,
                {"decision": ItemDecision.ERROR.value, "reason": f"{type(exc).__name__}: {exc}"},
            )
            await self._runs.bump_stat(run.id, "errors")
            return ItemDecision.ERROR
        finally:
            if tmp is not None:
                tmp.cleanup()
        if result.outcome == "applied":
            application_id = await self._record_application(run, rule, card)
            await self._runs.update_item(
                run.id,
                item.id,
                {
                    "decision": ItemDecision.APPLIED.value,
                    "reason": None,
                    "application_id": application_id,
                    "cv_document_id": rule.cv_document_id,
                },
            )
            await self._runs.bump_stat(run.id, "applied")
            await self._runs.append_log(run.id, f"Applied: {card.title} at {card.company}")
            await self._log(
                run.user_id,
                "auto_apply.applied",
                run.id,
                {
                    "title": card.title,
                    "company": card.company,
                    "rule": rule.name,
                    "application_id": application_id,
                    "url": card.url,
                },
            )
            return ItemDecision.APPLIED
        if result.outcome == "ready":
            await self._runs.update_item(
                run.id, item.id, {"decision": ItemDecision.SKIPPED.value, "reason": result.reason}
            )
            await self._runs.append_log(run.id, f"Dry run OK: {card.title} at {card.company}")
            return ItemDecision.SKIPPED
        if result.outcome == "needs_input":
            await self._runs.update_item(
                run.id,
                item.id,
                {
                    "decision": ItemDecision.NEEDS_INPUT.value,
                    "reason": result.reason,
                    "questions": result.questions,
                },
            )
            await self._runs.append_log(
                run.id,
                f"Needs your answers: {card.title} at {card.company} "
                f"({len(result.questions)} question(s))",
            )
            return ItemDecision.NEEDS_INPUT
        decision = ItemDecision.SKIPPED if result.outcome == "skipped" else ItemDecision.ERROR
        await self._runs.update_item(
            run.id, item.id, {"decision": decision.value, "reason": result.reason}
        )
        await self._runs.bump_stat(
            run.id, "skipped" if decision is ItemDecision.SKIPPED else "errors"
        )
        return decision

    async def _record_application(
        self, run: AutomationRun, rule: AutomationRule, card: JobCard
    ) -> str:
        view = await self._applications.create_from_snapshot(
            run.user_id,
            JobSnapshot(
                title=card.title,
                company=card.company,
                location=card.location,
                url=card.url,
                salary=card.salary,
                description=card.snippet or None,
            ),
            platform=PLATFORM,
            channel=Channel.LINK,
            status=ApplicationStatus.APPLIED,
            note=f"Applied automatically by rule '{rule.name}'.",
            cv_document_id=rule.cv_document_id,
        )
        await self._applied.insert_owned(
            run.user_id,
            {
                "external_id": card.external_id,
                "url": card.url,
                "run_id": run.id,
                "application_id": view.id,
                "applied_at": utcnow(),
                "extra": {"rule_id": rule.id},
            },
        )
        return view.id

    async def _add_item(
        self,
        run_id: str,
        rule: AutomationRule,
        card: JobCard,
        decision: ItemDecision,
        reason: str | None,
    ) -> RunItem:
        item = RunItem(
            id=str(ObjectId()),
            rule_id=rule.id,
            rule_name=rule.name,
            external_id=card.external_id,
            title=card.title,
            company=card.company,
            location=card.location,
            url=card.url,
            salary=card.salary,
            easy_apply=card.easy_apply,
            decision=decision,
            reason=reason,
            cv_document_id=rule.cv_document_id,
            updated_at=utcnow(),
        )
        await self._runs.add_item(run_id, item)
        if decision is ItemDecision.SKIPPED:
            await self._runs.bump_stat(run_id, "skipped")
        return item

    @staticmethod
    def _filter(card: JobCard, rule: AutomationRule) -> str | None:
        haystack = f"{card.title} {card.snippet}".lower()
        for word in rule.skip_keywords:
            if word.lower() in haystack:
                return f"Skip keyword '{word}'"
        if not card.easy_apply:
            return "No Easily apply (company-site application)"
        if rule.salary_floor:
            salary = _parse_salary(card.salary)
            if salary is not None and salary < rule.salary_floor:
                return f"Salary {salary:,} below floor {rule.salary_floor:,}"
        return None


def _start_of_today() -> datetime:
    now = utcnow()
    return datetime.combine(now.date(), time.min, tzinfo=now.tzinfo)


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name)[:60] or "cv"


async def process_queue_job(container: Container) -> None:
    service = container.resolve(AutomationService)
    settings = container.resolve(Settings)
    processed = await service.process_queue(settings.AUTOMATION_MAX_RUNS_PER_TICK)
    if processed:
        logger.info("automation_queue_processed", runs=processed)


async def retention_job(container: Container) -> None:
    settings = container.resolve(Settings)
    runs = container.resolve(RunsRepository)
    before = utcnow() - timedelta(days=settings.AUTOMATION_RUN_RETENTION_DAYS)
    deleted = await runs.delete_finished_before(before)
    if deleted:
        logger.info("automation_runs_pruned", deleted=deleted)
