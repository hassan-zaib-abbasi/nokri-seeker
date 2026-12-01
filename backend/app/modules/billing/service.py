import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.db import Database, Document
from app.core.entitlements import UNRESTRICTED, Entitlements, TokenLimits
from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.core.repository import to_object_id
from app.core.storage import FileStorage, new_storage_key
from app.modules.billing.models import (
    Decision,
    Feature,
    NewPlan,
    PaymentInfo,
    PlanInput,
    PlanRequestView,
    PlanView,
    RequestStatus,
    SubscriptionSource,
    SubscriptionUpdate,
    SubscriptionView,
)
from app.modules.system_settings.public import SystemSettingsPort
from app.modules.users.public import UsersPort

PLANS = "plans"
SUBSCRIPTIONS = "subscriptions"
REQUESTS = "plan_requests"
PROOF_NAMESPACE = "billing-proofs"
MIME = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "pdf": "application/pdf",
}


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class BillingService:
    def __init__(
        self,
        db: Database,
        settings: Settings,
        storage: FileStorage,
        users: UsersPort,
        system: SystemSettingsPort,
    ) -> None:
        self._plans = db[PLANS]
        self._subs = db[SUBSCRIPTIONS]
        self._requests = db[REQUESTS]
        self._settings = settings
        self.enabled = settings.BILLING_ENABLED
        self._storage = storage
        self._users = users
        self._system = system
        seed_dir = Path(settings.SEED_DIR)
        self._features = TypeAdapter(list[Feature]).validate_python(
            json.loads((seed_dir / settings.BILLING_FEATURES_FILE).read_text("utf-8"))
        )
        self._plans_file = seed_dir / settings.BILLING_PLANS_FILE
        self._cache: tuple[float, dict[str, Document]] | None = None

    async def ensure_indexes(self) -> None:
        await self._plans.create_index("key", unique=True)
        await self._subs.create_index("user_id", unique=True)
        await self._requests.create_index([("status", ASCENDING), ("created_at", DESCENDING)])
        await self._requests.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])

    async def seed(self) -> None:
        for plan in json.loads(self._plans_file.read_text("utf-8")):
            await self._plans.update_one(
                {"key": plan["key"]},
                {"$setOnInsert": {**plan, "updated_at": utcnow()}},
                upsert=True,
            )
        self._cache = None

    def features(self) -> list[Feature]:
        return self._features

    def _check_features(self, keys: list[str]) -> None:
        known = {f.key for f in self._features}
        unknown = [k for k in keys if k not in known]
        if unknown:
            raise ValidationAppError(
                f"Unknown features: {', '.join(unknown)}", code="unknown_feature"
            )

    async def _plan_docs(self) -> dict[str, Document]:
        ttl = self._settings.BILLING_CACHE_SECONDS
        if self._cache and ttl and time.monotonic() - self._cache[0] < ttl:
            return self._cache[1]
        docs = {d["key"]: d for d in await self._plans.find().to_list(length=None)}
        self._cache = (time.monotonic(), docs)
        return docs

    async def _plan_view(self, doc: Document) -> PlanView:
        currency = str(await self._system.get("billing.currency"))
        return PlanView(
            currency=currency,
            **{k: doc.get(k) for k in NewPlan.model_fields},
            updated_at=doc["updated_at"],
        )

    async def _default_plan(self) -> Document:
        docs = await self._plan_docs()
        found = next((d for d in docs.values() if d.get("is_default")), None)
        if found is None:
            raise NotFoundError("No default plan is configured")
        return found

    async def plans(self, active_only: bool) -> list[PlanView]:
        docs = sorted(
            (await self._plan_docs()).values(), key=lambda d: (d.get("sort_order", 0), d["key"])
        )
        return [await self._plan_view(d) for d in docs if d.get("active") or not active_only]

    async def create_plan(self, data: NewPlan) -> PlanView:
        self._check_features(data.features)
        if await self._plans.find_one({"key": data.key}):
            raise ConflictError("A plan with this key already exists", code="plan_exists")
        if data.is_default:
            await self._plans.update_many({}, {"$set": {"is_default": False}})
        doc = {**data.model_dump(), "updated_at": utcnow()}
        await self._plans.insert_one(doc)
        self._cache = None
        return await self._plan_view(doc)

    async def update_plan(self, key: str, data: PlanInput) -> PlanView:
        self._check_features(data.features)
        current = await self._plans.find_one({"key": key})
        if current is None:
            raise NotFoundError("Plan not found")
        if current.get("is_default") and (not data.is_default or not data.active):
            raise ValidationAppError(
                "Pick another default plan first", code="default_plan_required"
            )
        if data.is_default:
            await self._plans.update_many({"key": {"$ne": key}}, {"$set": {"is_default": False}})
        doc = await self._plans.find_one_and_update(
            {"key": key},
            {"$set": {**data.model_dump(), "updated_at": utcnow()}},
            return_document=ReturnDocument.AFTER,
        )
        self._cache = None
        assert doc is not None
        return await self._plan_view(doc)

    async def _resolve(self, user_id: str) -> tuple[Document, Document | None, bool]:
        """(plan, subscription, expired). Expired or missing subscriptions use the default plan."""
        sub = await self._subs.find_one({"user_id": user_id})
        docs = await self._plan_docs()
        expires = _aware(sub.get("expires_at")) if sub else None
        expired = bool(expires and expires <= utcnow())
        plan = docs.get(sub["plan_key"]) if sub and not expired else None
        return plan or await self._default_plan(), sub, expired

    @staticmethod
    def _effective(plan: Document, sub: Document | None) -> list[str]:
        features = set(plan.get("features", []))
        for key, on in (sub or {}).get("feature_overrides", {}).items():
            (features.add if on else features.discard)(key)
        return sorted(features)

    async def _is_admin(self, user_id: str) -> bool:
        try:
            user = await self._users.get(user_id)
        except NotFoundError:
            return False
        return self._settings.ADMIN_ROLE_KEY in user.roles

    async def for_user(self, user_id: str) -> Entitlements:
        if not self.enabled or await self._is_admin(user_id):
            return UNRESTRICTED
        plan, sub, _ = await self._resolve(user_id)
        return Entitlements(
            features=frozenset(self._effective(plan, sub)),
            plan_key=plan["key"],
            plan_name=plan["name"],
            limits=TokenLimits(
                daily_tokens=plan.get("daily_tokens"),
                monthly_tokens=plan.get("monthly_tokens"),
                daily_cost_usd=plan.get("daily_cost_usd"),
                monthly_cost_usd=plan.get("monthly_cost_usd"),
            ),
        )

    async def subscription(self, user_id: str) -> SubscriptionView:
        plan, sub, expired = await self._resolve(user_id)
        unrestricted = not self.enabled or await self._is_admin(user_id)
        features = [f.key for f in self._features] if unrestricted else self._effective(plan, sub)
        return SubscriptionView(
            user_id=user_id,
            plan=await self._plan_view(plan),
            started_at=sub.get("started_at") if sub and not expired else None,
            expires_at=sub.get("expires_at") if sub and not expired else None,
            expired=expired,
            source=(
                SubscriptionSource(sub["source"])
                if sub and not expired
                else SubscriptionSource.DEFAULT
            ),
            feature_overrides=(sub or {}).get("feature_overrides", {}),
            features=features,
            unrestricted=unrestricted,
        )

    async def set_subscription(
        self, user_id: str, data: SubscriptionUpdate, actor: str
    ) -> SubscriptionView:
        await self._users.get(user_id)
        self._check_features(list(data.feature_overrides))
        if data.plan_key not in await self._plan_docs():
            raise NotFoundError("Plan not found")
        await self._subs.update_one(
            {"user_id": user_id},
            {
                "$set": {
                    "plan_key": data.plan_key,
                    "expires_at": data.expires_at,
                    "feature_overrides": data.feature_overrides,
                    "source": SubscriptionSource.ADMIN.value,
                    "updated_by": actor,
                    "updated_at": utcnow(),
                },
                "$setOnInsert": {"started_at": utcnow()},
            },
            upsert=True,
        )
        return await self.subscription(user_id)

    async def payment_info(self) -> PaymentInfo:
        return PaymentInfo.model_validate(
            {
                "currency": await self._system.get("billing.currency"),
                "instructions": await self._system.get("billing.payment_instructions"),
                "methods": await self._system.get("billing.payment_methods"),
            }
        )

    async def create_request(
        self,
        user_id: str,
        plan_key: str,
        payment_method: str,
        transaction_ref: str,
        note: str | None,
        filename: str,
        data: bytes,
    ) -> PlanRequestView:
        plan = (await self._plan_docs()).get(plan_key)
        if plan is None or not plan.get("active"):
            raise NotFoundError("Plan not found")
        if not plan.get("price"):
            raise ValidationAppError("This plan is free and needs no payment", code="plan_is_free")
        methods = {m.name for m in (await self.payment_info()).methods}
        if payment_method not in methods:
            raise ValidationAppError(
                "Choose one of the listed payment methods", code="invalid_payment_method"
            )
        if await self._requests.find_one(
            {"user_id": user_id, "status": RequestStatus.PENDING.value}
        ):
            raise ConflictError(
                "You already have a request waiting for review", code="request_pending"
            )
        extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if extension not in self._settings.BILLING_PROOF_EXTENSIONS:
            raise ValidationAppError(
                f"Upload a screenshot ({', '.join(self._settings.BILLING_PROOF_EXTENSIONS)})",
                code="invalid_proof_type",
            )
        if not data:
            raise ValidationAppError("The payment screenshot is empty", code="invalid_proof_type")
        if len(data) > self._settings.BILLING_PROOF_MAX_MB * 1024 * 1024:
            raise ValidationAppError(
                f"The screenshot must be under {self._settings.BILLING_PROOF_MAX_MB} MB",
                code="proof_too_large",
            )
        key = new_storage_key(PROOF_NAMESPACE, extension)
        await self._storage.put(key, data)
        doc: Document = {
            "user_id": user_id,
            "plan_key": plan_key,
            "plan_name": plan["name"],
            "amount": plan["price"],
            "currency": await self._system.get("billing.currency"),
            "duration_days": plan["duration_days"],
            "payment_method": payment_method,
            "transaction_ref": transaction_ref.strip(),
            "note": note,
            "proof_key": key,
            "proof_name": filename,
            "proof_mime": MIME.get(extension, "application/octet-stream"),
            "status": RequestStatus.PENDING.value,
            "admin_note": None,
            "decided_by": None,
            "decided_at": None,
            "created_at": utcnow(),
        }
        result = await self._requests.insert_one(doc)
        return _request_view({**doc, "_id": result.inserted_id})

    async def _request(self, request_id: str, user_id: str | None = None) -> Document:
        query: Document = {"_id": to_object_id(request_id)}
        if user_id:
            query["user_id"] = user_id
        doc = await self._requests.find_one(query)
        if doc is None:
            raise NotFoundError("Request not found")
        return doc

    async def my_requests(self, user_id: str, limit: int) -> list[PlanRequestView]:
        cursor = (
            self._requests.find({"user_id": user_id}).sort("created_at", DESCENDING).limit(limit)
        )
        return [_request_view(d) for d in await cursor.to_list(length=limit)]

    async def pending_request(self, user_id: str) -> PlanRequestView | None:
        doc = await self._requests.find_one(
            {"user_id": user_id, "status": RequestStatus.PENDING.value}
        )
        return _request_view(doc) if doc else None

    async def cancel_request(self, user_id: str, request_id: str) -> PlanRequestView:
        doc = await self._request(request_id, user_id)
        if doc["status"] != RequestStatus.PENDING.value:
            raise ConflictError("Only pending requests can be cancelled", code="request_closed")
        return await self._set_status(doc, RequestStatus.CANCELLED, None, None)

    async def proof(self, request_id: str, user_id: str | None) -> tuple[bytes, str, str]:
        doc = await self._request(request_id, user_id)
        return await self._storage.get(doc["proof_key"]), doc["proof_mime"], doc["proof_name"]

    async def list_requests(
        self, status: RequestStatus | None, limit: int
    ) -> list[PlanRequestView]:
        query: Document = {"status": status.value} if status else {}
        docs = (
            await self._requests.find(query)
            .sort("created_at", DESCENDING)
            .limit(limit)
            .to_list(length=limit)
        )
        views = []
        for d in docs:
            view = _request_view(d)
            try:
                view.user_email = (await self._users.get(d["user_id"])).email
            except NotFoundError:
                view.user_email = None
            views.append(view)
        return views

    async def pending_count(self) -> int:
        return await self._requests.count_documents({"status": RequestStatus.PENDING.value})

    async def _set_status(
        self, doc: Document, status: RequestStatus, note: str | None, actor: str | None
    ) -> PlanRequestView:
        updated = await self._requests.find_one_and_update(
            {"_id": doc["_id"]},
            {
                "$set": {
                    "status": status.value,
                    "admin_note": note,
                    "decided_by": actor,
                    "decided_at": utcnow(),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return _request_view(updated)

    async def approve(self, request_id: str, decision: Decision, actor: str) -> PlanRequestView:
        doc = await self._request(request_id)
        if doc["status"] != RequestStatus.PENDING.value:
            raise ConflictError("This request was already decided", code="request_closed")
        if doc["plan_key"] not in await self._plan_docs():
            raise NotFoundError("The requested plan no longer exists")
        days = (
            decision.duration_days if decision.duration_days is not None else doc["duration_days"]
        )
        now = utcnow()
        sub = await self._subs.find_one({"user_id": doc["user_id"]})
        current_expiry = _aware(sub.get("expires_at")) if sub else None
        start = (
            current_expiry
            if sub
            and sub.get("plan_key") == doc["plan_key"]
            and current_expiry
            and current_expiry > now
            else now
        )
        expires = start + timedelta(days=days) if days else None
        await self._subs.update_one(
            {"user_id": doc["user_id"]},
            {
                "$set": {
                    "plan_key": doc["plan_key"],
                    "started_at": now,
                    "expires_at": expires,
                    "source": SubscriptionSource.REQUEST.value,
                    "updated_by": actor,
                    "updated_at": now,
                },
                "$setOnInsert": {"feature_overrides": {}},
            },
            upsert=True,
        )
        return await self._set_status(doc, RequestStatus.APPROVED, decision.note, actor)

    async def reject(self, request_id: str, decision: Decision, actor: str) -> PlanRequestView:
        doc = await self._request(request_id)
        if doc["status"] != RequestStatus.PENDING.value:
            raise ConflictError("This request was already decided", code="request_closed")
        if not decision.note:
            raise ValidationAppError(
                "Tell the user why the request was rejected", code="reason_required"
            )
        return await self._set_status(doc, RequestStatus.REJECTED, decision.note, actor)


def _request_view(doc: Document | None) -> PlanRequestView:
    if doc is None:
        raise NotFoundError("Request not found")
    fields: dict[str, Any] = {
        k: doc.get(k) for k in PlanRequestView.model_fields if k not in ("id", "user_email")
    }
    return PlanRequestView(id=str(doc["_id"]), **fields)
