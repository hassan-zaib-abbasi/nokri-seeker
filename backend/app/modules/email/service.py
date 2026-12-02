import email.utils
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import local_date, local_day_range, utcnow
from app.core.config import Settings
from app.core.crypto import DecryptionError, SecretBox
from app.core.db import Database, Document
from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.core.repository import to_object_id
from app.modules.ai.public import AIPort
from app.modules.applications.public import ApplicationsPort
from app.modules.audit.public import AuditPort, AuditRecord
from app.modules.candidate.public import CandidatePort
from app.modules.cv.public import check_edited_text
from app.modules.documents.public import DocumentsPort
from app.modules.email.schemas import (
    AccountInput,
    AccountView,
    ConnectionCheck,
    Direction,
    DraftRequest,
    EmailDraftOutput,
    EmailKind,
    MessageInput,
    MessageStatus,
    MessageUpdate,
    MessageView,
    Preset,
    Recipient,
    ReplyCheckResult,
)
from app.modules.email.transport.base import (
    Attachment,
    EmailSender,
    EmailTransportError,
    IncomingHeader,
    MailboxReader,
    MailServer,
    OutgoingMessage,
    Security,
)
from app.modules.system_settings.public import SystemSettingsPort

ACCOUNTS = "email_accounts"
MESSAGES = "email_messages"
EVENTS = {EmailKind.APPLICATION: "email_sent", EmailKind.FOLLOW_UP: "follow_up_sent"}


class EmailService:
    def __init__(
        self,
        db: Database,
        settings: Settings,
        secrets: SecretBox,
        sender: EmailSender,
        reader: MailboxReader,
        applications: ApplicationsPort,
        documents: DocumentsPort,
        candidate: CandidatePort,
        ai: AIPort,
        system: SystemSettingsPort,
        audit: AuditPort,
    ) -> None:
        self._audit = audit
        self._accounts = db[ACCOUNTS]
        self._messages = db[MESSAGES]
        self._settings = settings
        self._secrets = secrets
        self.sender = sender
        self.reader = reader
        self._applications = applications
        self._documents = documents
        self._candidate = candidate
        self._ai = ai
        self._system = system
        presets_file = Path(settings.SEED_DIR) / settings.EMAIL_PRESETS_FILE
        self._presets = TypeAdapter(list[Preset]).validate_python(
            json.loads(presets_file.read_text("utf-8"))
        )

    async def ensure_indexes(self) -> None:
        await self._accounts.create_index("user_id", unique=True)
        await self._messages.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await self._messages.create_index([("user_id", ASCENDING), ("application_id", ASCENDING)])
        await self._messages.create_index(
            [("user_id", ASCENDING), ("message_id", ASCENDING)],
            unique=True,
            partialFilterExpression={"message_id": {"$type": "string"}},
        )

    def presets(self) -> list[Preset]:
        return self._presets

    async def _account_doc(self, user_id: str) -> Document:
        doc = await self._accounts.find_one({"user_id": user_id})
        if doc is None:
            raise ValidationAppError("Connect your email account first", code="no_email_account")
        return doc

    async def account(self, user_id: str) -> AccountView | None:
        doc = await self._accounts.find_one({"user_id": user_id})
        return _account_view(doc) if doc else None

    async def save_account(self, user_id: str, data: AccountInput) -> AccountView:
        existing = await self._accounts.find_one({"user_id": user_id})
        if not data.password and not (existing and existing.get("password")):
            raise ValidationAppError("Enter the app password", code="password_required")
        if data.imap_enabled and not data.imap_host:
            raise ValidationAppError(
                "Enter the IMAP server or turn reply checks off", code="imap_required"
            )
        fields = data.model_dump(exclude={"password"}, mode="json")
        changes: Document = {**fields, "updated_at": utcnow()}
        if data.password:
            changes["password"] = self._secrets.encrypt(data.password.replace(" ", ""))
        connection_changed = (
            existing is None
            or data.password
            or any(
                existing.get(k) != fields[k]
                for k in ("username", "smtp_host", "smtp_port", "smtp_security", "imap_host")
            )
        )
        if connection_changed:
            changes["verified_at"] = None
        doc = await self._accounts.find_one_and_update(
            {"user_id": user_id},
            {"$set": changes, "$setOnInsert": {"user_id": user_id, "created_at": utcnow()}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        assert doc is not None
        return _account_view(doc)

    async def delete_account(self, user_id: str) -> None:
        await self._accounts.delete_one({"user_id": user_id})

    def _servers(self, doc: Document) -> tuple[MailServer, MailServer | None]:
        try:
            password = self._secrets.decrypt(doc["password"])
        except DecryptionError as exc:
            raise ValidationAppError(
                "Re-enter your app password", code="password_unreadable"
            ) from exc
        smtp = MailServer(
            doc["smtp_host"],
            doc["smtp_port"],
            doc["username"],
            password,
            Security(doc["smtp_security"]),
        )
        imap = None
        if doc.get("imap_enabled") and doc.get("imap_host"):
            imap = MailServer(
                doc["imap_host"],
                doc.get("imap_port") or 993,
                doc["username"],
                password,
                Security.SSL,
            )
        return smtp, imap

    async def test_account(self, user_id: str, send_test: bool) -> ConnectionCheck:
        doc = await self._account_doc(user_id)
        smtp, imap = self._servers(doc)
        result = ConnectionCheck(smtp="ok", imap="skipped" if imap is None else "ok")
        try:
            await self.sender.verify(smtp)
        except EmailTransportError as exc:
            result.smtp, result.smtp_error = "failed", str(exc)
        if imap is not None:
            try:
                await self.reader.verify(imap)
            except EmailTransportError as exc:
                result.imap, result.imap_error = "failed", str(exc)
        if result.smtp == "ok" and send_test:
            message = self._outgoing(
                doc,
                [("", doc["from_address"])],
                [],
                "Nokri Seeker test email",
                "Your email account is connected to Nokri Seeker.",
                [],
                None,
                [],
            )
            try:
                await self.sender.send(smtp, message)
                result.test_email_sent = True
            except EmailTransportError as exc:
                result.smtp, result.smtp_error = "failed", str(exc)
        if result.smtp == "ok" and result.imap != "failed":
            await self._accounts.update_one(
                {"_id": doc["_id"]}, {"$set": {"verified_at": utcnow()}}
            )
        return result

    def _outgoing(
        self,
        account: Document,
        to: list[tuple[str, str]],
        cc: list[tuple[str, str]],
        subject: str,
        body: str,
        attachments: list[Attachment],
        in_reply_to: str | None,
        references: list[str],
    ) -> OutgoingMessage:
        domain = account["from_address"].rpartition("@")[2] or None
        signature = (account.get("signature") or "").strip()
        return OutgoingMessage(
            from_name=account["from_name"],
            from_address=account["from_address"],
            to=to,
            cc=cc,
            subject=subject,
            body=f"{body.rstrip()}\n\n{signature}" if signature else body,
            message_id=email.utils.make_msgid(domain=domain),
            in_reply_to=in_reply_to,
            references=references,
            attachments=attachments,
        )

    async def _get(self, user_id: str, message_id: str) -> Document:
        doc = await self._messages.find_one({"_id": to_object_id(message_id), "user_id": user_id})
        if doc is None:
            raise NotFoundError("Email not found")
        return doc

    async def get(self, user_id: str, message_id: str) -> MessageView:
        return _message_view(await self._get(user_id, message_id))

    async def list_messages(
        self, user_id: str, application_id: str | None, limit: int
    ) -> list[MessageView]:
        query: Document = {"user_id": user_id}
        if application_id:
            query["application_id"] = application_id
        cursor = self._messages.find(query).sort("created_at", DESCENDING).limit(limit)
        return [_message_view(d) for d in await cursor.to_list(length=limit)]

    async def _check_attachments(self, user_id: str, ids: list[str]) -> None:
        for document_id in ids:
            await self._documents.get(user_id, document_id)

    async def create(
        self, user_id: str, data: MessageInput, issues: list[dict[str, Any]] | None = None
    ) -> MessageView:
        if data.application_id:
            await self._applications.get(user_id, data.application_id)
        await self._check_attachments(user_id, data.attachment_ids)
        account = await self._accounts.find_one({"user_id": user_id}) or {}
        now = utcnow()
        doc: Document = {
            "user_id": user_id,
            "application_id": data.application_id,
            "kind": data.kind.value,
            "direction": Direction.OUT.value,
            "status": MessageStatus.DRAFT.value,
            "from_name": account.get("from_name", ""),
            "from_address": account.get("from_address", ""),
            "to": [r.model_dump() for r in data.to],
            "cc": [r.model_dump() for r in data.cc],
            "subject": data.subject,
            "body": data.body,
            "attachment_ids": data.attachment_ids,
            "message_id": None,
            "in_reply_to": None,
            "references": [],
            "issues": issues or [],
            "error": None,
            "sent_at": None,
            "received_at": None,
            "created_at": now,
            "updated_at": now,
        }
        result = await self._messages.insert_one(doc)
        return _message_view({**doc, "_id": result.inserted_id})

    async def update(self, user_id: str, message_id: str, data: MessageUpdate) -> MessageView:
        doc = await self._get(user_id, message_id)
        if doc["status"] not in (MessageStatus.DRAFT.value, MessageStatus.FAILED.value):
            raise ConflictError("Sent emails cannot be edited", code="email_not_editable")
        changes = data.model_dump(exclude_none=True, mode="json")
        if data.attachment_ids is not None:
            await self._check_attachments(user_id, data.attachment_ids)
        if data.body is not None and data.body != doc["body"]:
            context = await self._candidate.context(user_id)
            if context:
                changes["issues"] = [
                    i.model_dump(mode="json")
                    for i in check_edited_text(context.profile, {"body": data.body})
                ]
        changes["updated_at"] = utcnow()
        updated = await self._messages.find_one_and_update(
            {"_id": doc["_id"]}, {"$set": changes}, return_document=ReturnDocument.AFTER
        )
        return _message_view(updated)

    async def delete(self, user_id: str, message_id: str) -> None:
        doc = await self._get(user_id, message_id)
        if doc["status"] == MessageStatus.SENT.value:
            raise ConflictError("Sent emails are kept for your records", code="email_not_deletable")
        await self._messages.delete_one({"_id": doc["_id"]})

    async def draft(self, user_id: str, request: DraftRequest) -> MessageView:
        if request.kind not in EVENTS:
            raise ValidationAppError(
                "Only application and follow-up emails can be drafted", code="invalid_kind"
            )
        context = await self._candidate.context(user_id)
        if context is None:
            raise ValidationAppError("Create your candidate profile first", code="no_profile")
        application = await self._applications.get(user_id, request.application_id)
        account = await self._accounts.find_one({"user_id": user_id}) or {}
        previous = await self._messages.find_one(
            {
                "user_id": user_id,
                "application_id": application.id,
                "direction": Direction.OUT.value,
                "status": MessageStatus.SENT.value,
            },
            sort=[("sent_at", DESCENDING)],
        )
        attachments = [
            i for i in (application.cv_document_id, application.cover_letter_document_id) if i
        ]
        names = [(await self._documents.get(user_id, i)).name for i in attachments]
        recipient = request.recipient or _last_recipient(previous)
        prompt = "email_draft" if request.kind == EmailKind.APPLICATION else "follow_up_draft"
        result = await self._ai.run(
            feature=prompt,
            user_id=user_id,
            prompt_key=prompt,
            variables={
                "job": application.job.model_dump(mode="json", exclude={"description"}),
                "status": application.status.value,
                "applied_at": (
                    application.applied_at.date().isoformat() if application.applied_at else None
                ),
                "today": utcnow().date().isoformat(),
                "recipient_name": recipient.name if recipient else None,
                "sender_name": account.get("from_name") or context.profile.full_name,
                "attachments": names,
                "previous": (
                    {
                        "subject": previous["subject"],
                        "body": previous["body"],
                        "sent_at": previous["sent_at"].date().isoformat(),
                    }
                    if previous
                    else None
                ),
                "instructions": request.instructions,
            },
            output=EmailDraftOutput,
            cached_context=context.ai_text,
            cache_key=None,
        )
        if result.data is None:
            raise ValidationAppError("The email could not be drafted", code="ai_invalid_output")
        issues = [
            i.model_dump(mode="json")
            for i in check_edited_text(context.profile, {"body": result.data.body})
        ]
        subject = result.data.subject
        if (
            request.kind == EmailKind.FOLLOW_UP
            and previous
            and not subject.lower().startswith("re:")
        ):
            subject = f"Re: {previous['subject']}"
        return await self.create(
            user_id,
            MessageInput(
                application_id=application.id,
                kind=request.kind,
                to=[recipient] if recipient else [],
                subject=subject,
                body=result.data.body,
                attachment_ids=attachments if request.kind == EmailKind.APPLICATION else [],
            ),
            issues,
        )

    async def send_to_self(self, user_id: str, subject: str, body: str) -> bool:
        """Platform notices (digests) go from the user's own account to themselves."""
        account = await self._accounts.find_one({"user_id": user_id})
        if account is None or not account.get("password"):
            return False
        smtp, _ = self._servers(account)
        message = self._outgoing(
            account,
            [(account["from_name"], account["from_address"])],
            [],
            subject,
            body,
            [],
            None,
            [],
        )
        try:
            await self.sender.send(smtp, message)
        except EmailTransportError:
            return False
        return True

    async def count_sent(self, since: datetime) -> int:
        return await self._messages.count_documents(
            {
                "direction": Direction.OUT.value,
                "status": MessageStatus.SENT.value,
                "sent_at": {"$gte": since},
                "kind": {"$ne": EmailKind.TEST.value},
            }
        )

    async def _sent_today(self, user_id: str) -> int:
        today = local_date(utcnow(), self._settings.APP_TIMEZONE)
        start, end = local_day_range(today, today, self._settings.APP_TIMEZONE)
        return await self._messages.count_documents(
            {
                "user_id": user_id,
                "direction": Direction.OUT.value,
                "status": MessageStatus.SENT.value,
                "sent_at": {"$gte": start, "$lt": end},
            }
        )

    async def send(self, user_id: str, message_id: str, confirm: bool) -> MessageView:
        if not confirm:
            raise ValidationAppError(
                "Confirm that you want to send this email", code="consent_required"
            )
        doc = await self._get(user_id, message_id)
        if doc["status"] not in (MessageStatus.DRAFT.value, MessageStatus.FAILED.value):
            raise ConflictError("This email was already sent", code="email_already_sent")
        if not doc["to"]:
            raise ValidationAppError("Add at least one recipient", code="recipient_required")
        if not doc["subject"].strip() or not doc["body"].strip():
            raise ValidationAppError("Add a subject and a message", code="email_incomplete")
        limit = int(await self._system.get("email.daily_send_limit"))
        if await self._sent_today(user_id) >= limit:
            raise ValidationAppError(
                f"You can send up to {limit} emails a day", code="email_daily_limit"
            )
        account = await self._account_doc(user_id)
        smtp, _ = self._servers(account)
        attachments = await self._attachments(user_id, doc["attachment_ids"])
        in_reply_to, references = None, []
        if doc["kind"] == EmailKind.FOLLOW_UP.value and doc.get("application_id"):
            previous = await self._messages.find_one(
                {
                    "user_id": user_id,
                    "application_id": doc["application_id"],
                    "message_id": {"$type": "string"},
                    "_id": {"$ne": doc["_id"]},
                },
                sort=[("created_at", DESCENDING)],
            )
            if previous:
                in_reply_to = previous["message_id"]
                references = [*previous.get("references", []), previous["message_id"]]
        message = self._outgoing(
            account,
            [(r["name"], r["email"]) for r in doc["to"]],
            [(r["name"], r["email"]) for r in doc["cc"]],
            doc["subject"],
            doc["body"],
            attachments,
            in_reply_to,
            references,
        )
        try:
            await self.sender.send(smtp, message)
        except EmailTransportError as exc:
            failed = await self._messages.find_one_and_update(
                {"_id": doc["_id"]},
                {
                    "$set": {
                        "status": MessageStatus.FAILED.value,
                        "error": str(exc),
                        "updated_at": utcnow(),
                    }
                },
                return_document=ReturnDocument.AFTER,
            )
            await self._log(user_id, "email.failed", failed, {"error": str(exc)})
            return _message_view(failed)
        now = utcnow()
        sent = await self._messages.find_one_and_update(
            {"_id": doc["_id"]},
            {
                "$set": {
                    "status": MessageStatus.SENT.value,
                    "message_id": message.message_id,
                    "in_reply_to": in_reply_to,
                    "references": references,
                    "from_name": message.from_name,
                    "from_address": message.from_address,
                    "body": message.body,
                    "error": None,
                    "sent_at": now,
                    "updated_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        kind = EmailKind(doc["kind"])
        if doc.get("application_id") and kind in EVENTS:
            await self._applications.attach(
                user_id, doc["application_id"], "email_ids", str(doc["_id"]), EVENTS[kind]
            )
        await self._log(user_id, "email.sent", sent, {"kind": doc["kind"]})
        return _message_view(sent)

    async def _log(
        self, user_id: str, action: str, doc: Document | None, extra: dict[str, Any]
    ) -> None:
        if doc is None:
            return
        await self._audit.record_quietly(
            AuditRecord(
                actor_id=user_id,
                action=action,
                target_type="email",
                target_id=str(doc["_id"]),
                changes={
                    "to": [r["email"] for r in doc["to"]],
                    "from": doc.get("from_address"),
                    "subject": doc["subject"],
                    "application_id": doc.get("application_id"),
                    **extra,
                },
            )
        )

    async def _attachments(self, user_id: str, ids: list[str]) -> list[Attachment]:
        files = [await self._documents.get_file(user_id, i) for i in ids]
        total = sum(len(f.data) for f in files)
        if total > self._settings.EMAIL_MAX_ATTACHMENTS_MB * 1024 * 1024:
            raise ValidationAppError(
                f"Attachments exceed {self._settings.EMAIL_MAX_ATTACHMENTS_MB} MB",
                code="attachments_too_large",
            )
        return [
            Attachment(
                filename=f"{f.document.name}.{f.document.extension}",
                mime=f.document.mime,
                data=f.data,
            )
            for f in files
        ]

    async def check_replies(self, user_id: str, application_id: str | None) -> ReplyCheckResult:
        account = await self._account_doc(user_id)
        _, imap = self._servers(account)
        if imap is None:
            raise ValidationAppError(
                "Turn on reply checks (IMAP) in your email settings", code="imap_disabled"
            )
        since = utcnow() - timedelta(days=self._settings.EMAIL_REPLY_LOOKBACK_DAYS)
        query: Document = {
            "user_id": user_id,
            "direction": Direction.OUT.value,
            "status": MessageStatus.SENT.value,
            "application_id": {"$ne": None},
            "sent_at": {"$gte": since},
        }
        if application_id:
            query["application_id"] = application_id
        sent = await self._messages.find(query).to_list(length=None)
        if not sent:
            return ReplyCheckResult(checked=0, new_replies=0, applications=[])
        by_message_id = {d["message_id"]: d for d in sent if d.get("message_id")}
        by_address: dict[str, Document] = {}
        for d in sorted(sent, key=lambda x: x["sent_at"]):
            for r in d["to"]:
                by_address[r["email"].lower()] = d
        known = {
            d["message_id"]
            for d in await self._messages.find(
                {"user_id": user_id, "direction": Direction.IN.value}, {"message_id": 1}
            ).to_list(length=None)
        }
        earliest = min(d["sent_at"] for d in sent)

        def match(header: IncomingHeader) -> Document | None:
            for ref in [header.in_reply_to, *header.references]:
                if ref and ref in by_message_id:
                    return by_message_id[ref]
            original = by_address.get(header.from_address)
            if original and (
                header.date is None or _aware(header.date) >= _aware(original["sent_at"])
            ):
                return original
            return None

        def wanted(header: IncomingHeader) -> bool:
            return (
                bool(header.message_id)
                and header.message_id not in known
                and match(header) is not None
            )

        try:
            found = await self.reader.fetch(
                imap, earliest, self._settings.EMAIL_REPLY_MAX_MESSAGES, wanted
            )
        except EmailTransportError as exc:
            raise ValidationAppError(str(exc), code="imap_failed") from exc
        touched: list[str] = []
        for item in found:
            original = match(item.header)
            if original is None:
                continue
            at = item.header.date or utcnow()
            inserted = await self._messages.insert_one(
                {
                    "user_id": user_id,
                    "application_id": original["application_id"],
                    "kind": EmailKind.REPLY.value,
                    "direction": Direction.IN.value,
                    "status": MessageStatus.RECEIVED.value,
                    "from_name": item.header.from_name,
                    "from_address": item.header.from_address,
                    "to": [{"name": account["from_name"], "email": account["from_address"]}],
                    "cc": [],
                    "subject": item.header.subject,
                    "body": item.body,
                    "attachment_ids": [],
                    "message_id": item.header.message_id,
                    "in_reply_to": item.header.in_reply_to,
                    "references": item.header.references,
                    "issues": [],
                    "error": None,
                    "sent_at": None,
                    "received_at": at,
                    "created_at": utcnow(),
                    "updated_at": utcnow(),
                }
            )
            await self._applications.mark_reply(user_id, original["application_id"], at)
            await self._log(
                user_id,
                "email.reply_received",
                {
                    "_id": inserted.inserted_id,
                    "to": [],
                    "from_address": item.header.from_address,
                    "subject": item.header.subject,
                    "application_id": original["application_id"],
                },
                {"in_reply_to_email": str(original["_id"])},
            )
            if original["application_id"] not in touched:
                touched.append(original["application_id"])
        return ReplyCheckResult(checked=len(sent), new_replies=len(found), applications=touched)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _last_recipient(previous: Document | None) -> Recipient | None:
    if previous and previous.get("to"):
        return Recipient.model_validate(previous["to"][0])
    return None


def _account_view(doc: Document) -> AccountView:
    return AccountView(
        **{k: doc.get(k) for k in AccountView.model_fields if k not in ("has_password",)},
        has_password=bool(doc.get("password")),
    )


def _message_view(doc: Document | None) -> MessageView:
    if doc is None:
        raise NotFoundError("Email not found")
    return MessageView(
        id=str(doc["_id"]), **{k: doc.get(k) for k in MessageView.model_fields if k != "id"}
    )
