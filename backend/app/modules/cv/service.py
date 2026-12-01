import json
import secrets
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import utcnow
from app.core.db import Database, Document
from app.core.errors import NotFoundError, ValidationAppError
from app.core.repository import to_object_id
from app.modules.ai.public import AIPort, AIProviderError
from app.modules.applications.public import ApplicationsPort
from app.modules.candidate.public import CandidateContext, CandidatePort, SkillsPort
from app.modules.cv import builder, guard
from app.modules.cv.ats import ATSInput, evaluate
from app.modules.cv.schemas import (
    ATSReport,
    ATSSuggestionsOutput,
    CoverLetterContent,
    CoverLetterOutput,
    CVContent,
    DraftKind,
    DraftStatus,
    DraftView,
    FactCheckOutput,
    GroundingIssue,
    IssueSeverity,
    JobRef,
    TailoredCVOutput,
)
from app.modules.documents.public import (
    DocumentKind,
    DocumentsPort,
    DocumentView,
    TemplateKind,
    TemplatesPort,
    TemplateView,
)
from app.modules.jobs.public import JobsPort
from app.modules.matching.public import JobAnalysis, MatchingPort
from app.modules.system_settings.public import SystemSettingsPort

DRAFTS = "cv_drafts"
ATS_SETTINGS = (
    "ats.weights",
    "ats.word_range",
    "ats.max_pages",
    "ats.quantified_ratio",
    "matching.must_have_weight",
)
TARGET_FIELDS = {"job_id", "application_id", "job_text", "instructions", "tone"}
JOB_FIELDS = {
    "title",
    "company",
    "location",
    "work_mode",
    "employment_type",
    "description",
    "skills",
}


class JobTarget(BaseModel):
    job_id: str | None = None
    application_id: str | None = None
    job_text: str | None = Field(default=None, max_length=30000)


class ATSRequest(JobTarget):
    document_id: str | None = None
    draft_id: str | None = None


class GenerateRequest(JobTarget):
    instructions: str | None = Field(default=None, max_length=1000)
    tone: str | None = Field(default=None, max_length=60)
    regenerate: bool = False


class RefineRequest(BaseModel):
    feedback: str = Field(min_length=1, max_length=1000)
    trust_feedback: bool = Field(
        default=False, description="The feedback states true facts about the candidate"
    )
    tone: str | None = Field(default=None, max_length=60)


@dataclass(frozen=True)
class Round:
    """The draft a refine round starts from and the guidance given so far."""

    parent: Document
    feedback: list[str]
    job: "ResolvedJob | None" = None
    notes: tuple[str, ...] = ()


class SaveDraft(BaseModel):
    template_key: str | None = None
    format: str = Field(default="pdf", pattern="^(pdf|docx)$")
    name: str | None = Field(default=None, max_length=200)
    application_id: str | None = None


class BuildRequest(BaseModel):
    template_key: str | None = None
    format: str = Field(default="pdf", pattern="^(pdf|docx)$")
    name: str | None = Field(default=None, max_length=200)


@dataclass(frozen=True)
class ResolvedJob:
    ref: JobRef | None
    payload: dict[str, Any] | None
    analysis: JobAnalysis | None
    must_have: list[str]
    nice_to_have: list[str]
    application_id: str | None


class CVService:
    def __init__(
        self,
        db: Database,
        candidate: CandidatePort,
        skills: SkillsPort,
        documents: DocumentsPort,
        templates: TemplatesPort,
        jobs: JobsPort,
        matching: MatchingPort,
        applications: ApplicationsPort,
        ai: AIPort,
        settings: SystemSettingsPort,
    ) -> None:
        self._drafts = db[DRAFTS]
        self._candidate = candidate
        self._skills = skills
        self._documents = documents
        self._templates = templates
        self._jobs = jobs
        self._matching = matching
        self._applications = applications
        self._ai = ai
        self._settings = settings

    async def ensure_indexes(self) -> None:
        await self._drafts.create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])

    async def _context(self, user_id: str) -> CandidateContext:
        context = await self._candidate.context(user_id)
        if context is None:
            raise ValidationAppError("Create your candidate profile first", code="no_profile")
        return context

    async def templates(self) -> list[TemplateView]:
        found: list[TemplateView] = []
        for kind in (TemplateKind.CV, TemplateKind.COVER_LETTER):
            found += await self._templates.list_templates(kind, active_only=True)
        return found

    async def base(self, user_id: str) -> CVContent:
        return builder.from_profile((await self._context(user_id)).profile)

    async def render(
        self, kind: DraftKind, template_key: str | None, fmt: str, content: dict[str, Any]
    ) -> bytes:
        template_kind = TemplateKind.CV if kind == DraftKind.CV else TemplateKind.COVER_LETTER
        return await self._templates.render(template_key, template_kind, fmt, content)

    async def preview(
        self,
        user_id: str,
        kind: DraftKind,
        template_key: str | None,
        content: dict[str, Any] | None,
    ) -> bytes:
        if content is None:
            content = (await self.base(user_id)).model_dump(mode="json")
        return await self.render(kind, template_key, "pdf", _validated(kind, content))

    async def build(self, user_id: str, body: BuildRequest) -> DocumentView:
        context = await self._context(user_id)
        cv = builder.from_profile(context.profile)
        data = await self.render(
            DraftKind.CV, body.template_key, body.format, cv.model_dump(mode="json")
        )
        name = body.name or f"CV - {context.profile.full_name or 'profile'}"
        return await self._documents.store_generated(
            user_id, name, DocumentKind.CV, body.format, data
        )

    async def _resolve_job(self, user_id: str, target: JobTarget) -> ResolvedJob:
        application_id = target.application_id
        job_id = target.job_id
        snapshot: dict[str, Any] | None = None
        if application_id:
            application = await self._applications.get(user_id, application_id)
            job_id = job_id or application.job_id
            snapshot = application.job.model_dump(mode="json")
        if job_id:
            job = await self._jobs.get(user_id, job_id)
            payload = job.model_dump(mode="json", include=JOB_FIELDS)
            analysis = await self._matching.analysis_for(user_id, job_id)
            ref = JobRef(id=job_id, title=job.title, company=job.company)
            skills = list(job.skills)
        elif snapshot or target.job_text:
            payload = snapshot or {"title": "", "company": "", "description": target.job_text}
            if target.job_text:
                payload["description"] = target.job_text
            analysis = None
            ref = JobRef(title=payload.get("title") or "Job", company=payload.get("company") or "")
            skills = self._skills.find_in_text(str(payload.get("description") or ""))
        else:
            return ResolvedJob(None, None, None, [], [], None)
        must = [s.name for s in analysis.must_have] if analysis else []
        nice = [s.name for s in analysis.nice_to_have] if analysis else []
        must_have = self._skills.normalize_many(must)
        nice_to_have = self._skills.normalize_many([*nice, *skills])
        return ResolvedJob(
            ref,
            payload,
            analysis,
            must_have,
            [s for s in nice_to_have if s not in must_have],
            application_id,
        )

    async def _ats_settings(self) -> dict[str, Any]:
        return {key: await self._settings.get(key) for key in ATS_SETTINGS}

    async def _cv_source(
        self, user_id: str, request: ATSRequest
    ) -> tuple[str, list[str] | None, int | None, int, str]:
        if request.document_id:
            parsed = await self._documents.get_parsed(user_id, request.document_id)
            context = await self._candidate.context(user_id)
            roles = len(context.profile.experience) if context else 0
            return parsed.text, None, parsed.pages, roles, "document"
        if request.draft_id:
            draft = await self._get(user_id, request.draft_id)
            if draft["kind"] != DraftKind.CV.value:
                raise ValidationAppError("ATS checks need a CV draft", code="not_a_cv")
            cv = CVContent.model_validate(draft["content"])
            source = "draft"
        else:
            cv = await self.base(user_id)
            source = "profile"
        bullets = [b for role in cv.experience for b in role.bullets]
        return builder.as_text(cv), bullets, None, len(cv.experience), source

    async def ats(self, user_id: str, request: ATSRequest) -> ATSReport:
        text, bullets, pages, roles, source = await self._cv_source(user_id, request)
        job = await self._resolve_job(user_id, request)
        return evaluate(
            ATSInput(
                text=text,
                found_skills=self._skills.find_in_text(text),
                bullets=bullets,
                pages=pages,
                must_have=job.must_have,
                nice_to_have=job.nice_to_have,
                roles=roles,
                source=source,
            ),
            await self._ats_settings(),
        )

    async def ats_suggestions(self, user_id: str, request: ATSRequest) -> ATSSuggestionsOutput:
        context = await self._context(user_id)
        text, *_ = await self._cv_source(user_id, request)
        report = await self.ats(user_id, request)
        job = await self._resolve_job(user_id, request)
        result = await self._ai.run(
            feature="ats_suggestions",
            user_id=user_id,
            prompt_key="ats_suggestions",
            variables={
                "cv_text": text,
                "report": report.model_dump(mode="json"),
                "job": job.payload,
            },
            output=ATSSuggestionsOutput,
            cached_context=context.ai_text,
            cache_key={
                "text": text,
                "job": job.payload,
                "profile_version": context.profile_version,
            },
        )
        if result.data is None:
            raise ValidationAppError("No suggestions could be generated", code="ai_invalid_output")
        return result.data

    async def _fact_check(
        self,
        user_id: str,
        context: CandidateContext,
        items: list[dict[str, str]],
        notes: list[str],
    ) -> tuple[list[GroundingIssue], bool]:
        if not items or not await self._settings.get("cv.fact_check"):
            return [], False
        try:
            result = await self._ai.run(
                feature="fact_check",
                user_id=user_id,
                prompt_key="fact_check",
                variables={"items": items, "candidate_notes": notes},
                output=FactCheckOutput,
                cached_context=context.ai_text,
                cache_key={
                    "items": items,
                    "notes": notes,
                    "profile_version": context.profile_version,
                },
            )
        except AIProviderError:
            return [
                GroundingIssue(
                    severity=IssueSeverity.WARNING,
                    code="fact_check_failed",
                    message="The AI fact check could not run; review the text yourself",
                )
            ], False
        claims = result.data.unsupported if result.data else []

        def where(text: str) -> str | None:
            return next((i["where"] for i in items if text and text in i["text"]), None)

        return [
            GroundingIssue(
                severity=IssueSeverity.ERROR,
                code="fact_check",
                message=c.reason,
                text=c.text,
                where=where(c.text),
            )
            for c in claims
        ], result.data is not None

    def _require_job(self, job: ResolvedJob) -> tuple[JobRef, dict[str, Any]]:
        if job.ref is None or job.payload is None:
            raise ValidationAppError(
                "Choose a job, an application or paste a job description", code="job_required"
            )
        return job.ref, job.payload

    def _variables(
        self,
        job: ResolvedJob,
        payload: dict[str, Any],
        body: GenerateRequest,
        round_: Round | None,
    ) -> dict[str, Any]:
        return {
            "job": payload,
            "analysis": job.analysis.model_dump(mode="json") if job.analysis else None,
            "instructions": body.instructions,
            "previous_draft": round_.parent["content"] if round_ else None,
            "earlier_feedback": round_.feedback[:-1] if round_ else [],
            "feedback": round_.feedback[-1] if round_ else None,
            "candidate_notes": list(round_.notes) if round_ else [],
        }

    def _cache_key(
        self,
        context: CandidateContext,
        payload: dict[str, Any],
        body: GenerateRequest,
        round_: Round | None,
    ) -> dict[str, Any]:
        return {
            "job": payload,
            "profile_version": context.profile_version,
            "instructions": body.instructions,
            "tone": body.tone,
            "nonce": secrets.token_hex(8) if body.regenerate else None,
            "previous_draft": round_.parent["content"] if round_ else None,
            "feedback": round_.feedback if round_ else None,
            "candidate_notes": list(round_.notes) if round_ else [],
        }

    async def refine(self, user_id: str, draft_id: str, body: RefineRequest) -> DraftView:
        """Run another generation round from a draft (with the user's edits) plus guidance."""
        parent = await self._get(user_id, draft_id)
        target = parent.get("target") or {
            "job_id": (parent.get("job") or {}).get("id"),
            "application_id": parent.get("application_id"),
        }
        request = GenerateRequest.model_validate(
            {**target, "tone": body.tone or target.get("tone")}
        )
        known = any(target.get(k) for k in ("job_id", "application_id", "job_text"))
        feedback = body.feedback.strip()
        notes = [*parent.get("trusted_facts", []), *([feedback] if body.trust_feedback else [])]
        round_ = Round(
            parent,
            [*parent.get("feedback", []), feedback],
            None if known else _job_from_draft(parent),
            tuple(notes),
        )
        if parent["kind"] == DraftKind.CV.value:
            return await self.tailor(user_id, request, round_)
        return await self.cover_letter(user_id, request, round_)

    async def tailor(
        self, user_id: str, body: GenerateRequest, round_: Round | None = None
    ) -> DraftView:
        context = await self._context(user_id)
        job = round_.job if round_ and round_.job else await self._resolve_job(user_id, body)
        ref, payload = self._require_job(job)
        max_bullets = int(await self._settings.get("cv.max_bullets_per_role"))
        result = await self._ai.run(
            feature="cv_tailor",
            user_id=user_id,
            prompt_key="cv_tailor",
            variables={
                **self._variables(job, payload, body, round_),
                "max_bullets": max_bullets,
            },
            output=TailoredCVOutput,
            cached_context=context.ai_text,
            cache_key=self._cache_key(context, payload, body, round_),
        )
        if result.data is None:
            raise ValidationAppError("The CV could not be tailored", code="ai_invalid_output")
        tailored = result.data
        for role in tailored.experience:
            role.bullets = role.bullets[:max_bullets]
        notes = list(round_.notes) if round_ else []
        issues = guard.check_cv(context.profile, tailored, notes)
        content = builder.apply_tailoring(context.profile, tailored)
        items = [{"where": "summary", "text": content.summary or ""}] + [
            {"where": r.id, "text": b} for r in content.experience for b in r.bullets
        ]
        checked, fact_checked = await self._fact_check(
            user_id, context, [i for i in items if i["text"]], notes
        )
        return await self._insert(
            user_id,
            DraftKind.CV,
            ref,
            job.application_id,
            builder.from_profile(context.profile).model_dump(mode="json"),
            content.model_dump(mode="json"),
            issues + checked,
            tailored.notes,
            tailored.keywords_used,
            context.profile_version,
            fact_checked,
            _lineage(body, round_),
        )

    async def cover_letter(
        self, user_id: str, body: GenerateRequest, round_: Round | None = None
    ) -> DraftView:
        context = await self._context(user_id)
        job = round_.job if round_ and round_.job else await self._resolve_job(user_id, body)
        ref, payload = self._require_job(job)
        result = await self._ai.run(
            feature="cover_letter",
            user_id=user_id,
            prompt_key="cover_letter",
            variables={
                **self._variables(job, payload, body, round_),
                "tone": body.tone or await self._settings.get("cv.cover_letter_tone"),
                "max_words": int(await self._settings.get("cv.cover_letter_max_words")),
            },
            output=CoverLetterOutput,
            cached_context=context.ai_text,
            cache_key=self._cache_key(context, payload, body, round_),
        )
        if result.data is None:
            raise ValidationAppError(
                "The cover letter could not be written", code="ai_invalid_output"
            )
        letter = result.data
        notes = list(round_.notes) if round_ else []
        issues = guard.check_cover_letter(context.profile, letter, notes)
        content = CoverLetterContent(
            person=builder.person_of(context.profile),
            recipient={"name": None, "company": ref.company},
            date=utcnow().strftime("%d %B %Y").lstrip("0"),
            greeting=letter.greeting,
            paragraphs=[p.text for p in letter.paragraphs],
            closing=(letter.closing.strip().splitlines() or [""])[0].strip(),
        )
        items = [
            {"where": f"paragraph-{i + 1}", "text": p} for i, p in enumerate(content.paragraphs)
        ]
        checked, fact_checked = await self._fact_check(user_id, context, items, notes)
        return await self._insert(
            user_id,
            DraftKind.COVER_LETTER,
            ref,
            job.application_id,
            {},
            content.model_dump(mode="json"),
            issues + checked,
            [],
            [],
            context.profile_version,
            fact_checked,
            _lineage(body, round_),
        )

    async def _insert(
        self,
        user_id: str,
        kind: DraftKind,
        job: JobRef,
        application_id: str | None,
        base: dict[str, Any],
        content: dict[str, Any],
        issues: list[GroundingIssue],
        notes: list[str],
        keywords: list[str],
        profile_version: int,
        fact_checked: bool,
        lineage: Document,
    ) -> DraftView:
        now = utcnow()
        doc: Document = {
            "user_id": user_id,
            "kind": kind.value,
            "status": DraftStatus.DRAFT.value,
            "job": job.model_dump(),
            "application_id": application_id,
            "base": base,
            "content": content,
            "issues": [i.model_dump(mode="json") for i in issues],
            "notes": notes,
            "keywords_used": keywords,
            "profile_version": profile_version,
            "document_id": None,
            "fact_checked": fact_checked,
            **lineage,
            "created_at": now,
            "updated_at": now,
        }
        result = await self._drafts.insert_one(doc)
        return _view({**doc, "_id": result.inserted_id})

    async def _get(self, user_id: str, draft_id: str) -> Document:
        doc = await self._drafts.find_one({"_id": to_object_id(draft_id), "user_id": user_id})
        if doc is None:
            raise NotFoundError("Draft not found")
        return doc

    async def get(self, user_id: str, draft_id: str) -> DraftView:
        return _view(await self._get(user_id, draft_id))

    async def list_drafts(
        self, user_id: str, kind: DraftKind | None, application_id: str | None, limit: int
    ) -> list[DraftView]:
        query: Document = {"user_id": user_id}
        if kind:
            query["kind"] = kind.value
        if application_id:
            query["application_id"] = application_id
        cursor = self._drafts.find(query, {"base": 0}).sort("updated_at", DESCENDING).limit(limit)
        return [_view({"base": {}, **d}) for d in await cursor.to_list(length=limit)]

    async def update(self, user_id: str, draft_id: str, content: dict[str, Any]) -> DraftView:
        draft = await self._get(user_id, draft_id)
        kind = DraftKind(draft["kind"])
        validated = _validated(kind, content)
        context = await self._context(user_id)
        texts = _texts(kind, validated)
        current = set(texts.values())
        kept = [
            i
            for i in draft["issues"]
            if i.get("text") is None or any(i["text"] in text for text in current)
        ]
        changed = {
            k: v for k, v in texts.items() if v not in _texts(kind, draft["content"]).values()
        }
        issues = kept + [
            i.model_dump(mode="json")
            for i in guard.check_edited_text(
                context.profile, changed, draft.get("trusted_facts", [])
            )
        ]
        doc = await self._drafts.find_one_and_update(
            {"_id": draft["_id"]},
            {"$set": {"content": validated, "issues": issues, "updated_at": utcnow()}},
            return_document=ReturnDocument.AFTER,
        )
        return _view(doc)

    async def delete(self, user_id: str, draft_id: str) -> None:
        draft = await self._get(user_id, draft_id)
        await self._drafts.delete_one({"_id": draft["_id"]})

    async def save(
        self, user_id: str, draft_id: str, body: SaveDraft
    ) -> tuple[DraftView, DocumentView]:
        draft = await self._get(user_id, draft_id)
        kind = DraftKind(draft["kind"])
        data = await self.render(kind, body.template_key, body.format, draft["content"])
        job = draft.get("job") or {}
        label = "CV" if kind == DraftKind.CV else "Cover letter"
        name = body.name or " - ".join(
            x for x in [label, job.get("title"), job.get("company")] if x
        )
        doc_kind = DocumentKind.CV if kind == DraftKind.CV else DocumentKind.COVER_LETTER
        document = await self._documents.store_generated(user_id, name, doc_kind, body.format, data)
        application_id = body.application_id or draft.get("application_id")
        if application_id:
            field = "cv_document_id" if kind == DraftKind.CV else "cover_letter_document_id"
            event = "cv_attached" if kind == DraftKind.CV else "cover_letter_attached"
            await self._applications.attach(user_id, application_id, field, document.id, event)
        updated = await self._drafts.find_one_and_update(
            {"_id": draft["_id"]},
            {
                "$set": {
                    "status": DraftStatus.SAVED.value,
                    "document_id": document.id,
                    "application_id": application_id,
                    "updated_at": utcnow(),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return _view(updated), document


def _job_from_draft(draft: Document) -> ResolvedJob:
    """Older drafts from pasted text did not keep the job description; refine from what is left."""
    ref = JobRef.model_validate(draft.get("job") or {"title": "Job", "company": ""})
    payload = {
        "title": ref.title,
        "company": ref.company,
        "description": None,
        "note": "The full job description was not kept. The previous draft is already "
        "tailored to this job; its keywords were: " + ", ".join(draft.get("keywords_used", [])),
    }
    return ResolvedJob(ref, payload, None, [], [], draft.get("application_id"))


def _lineage(body: GenerateRequest, round_: Round | None) -> Document:
    """What a later refine round needs: the original job target and the feedback so far."""
    return {
        "target": body.model_dump(include=TARGET_FIELDS),
        "round": round_.parent.get("round", 1) + 1 if round_ else 1,
        "parent_id": str(round_.parent["_id"]) if round_ else None,
        "feedback": round_.feedback if round_ else [],
        "trusted_facts": list(round_.notes) if round_ else [],
    }


def _validated(kind: DraftKind, content: dict[str, Any]) -> dict[str, Any]:
    model: type[BaseModel] = CVContent if kind == DraftKind.CV else CoverLetterContent
    try:
        return model.model_validate(content).model_dump(mode="json")
    except ValidationError as exc:
        raise ValidationAppError(
            "The draft content is not valid",
            code="invalid_draft",
            details={"errors": json.loads(exc.json())},
        ) from exc


def _texts(kind: DraftKind, content: dict[str, Any]) -> dict[str, str]:
    if kind == DraftKind.COVER_LETTER:
        return {f"paragraph-{i + 1}": p for i, p in enumerate(content.get("paragraphs", []))}
    texts = {"summary": content.get("summary") or ""}
    for role in content.get("experience", []):
        for i, bullet in enumerate(role.get("bullets", [])):
            texts[f"{role.get('id')}#{i}"] = bullet
    return texts


def _view(doc: Document | None) -> DraftView:
    if doc is None:
        raise NotFoundError("Draft not found")
    return DraftView(
        id=str(doc["_id"]),
        kind=doc["kind"],
        status=doc["status"],
        job=doc.get("job"),
        application_id=doc.get("application_id"),
        base=doc.get("base") or {},
        content=doc["content"],
        issues=doc.get("issues", []),
        notes=doc.get("notes", []),
        keywords_used=doc.get("keywords_used", []),
        profile_version=doc["profile_version"],
        document_id=doc.get("document_id"),
        fact_checked=doc.get("fact_checked", False),
        round=doc.get("round", 1),
        parent_id=doc.get("parent_id"),
        feedback=doc.get("feedback", []),
        trusted_facts=doc.get("trusted_facts", []),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )
