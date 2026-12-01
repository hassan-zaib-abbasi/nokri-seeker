from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi import FastAPI

from app.core.db import MongoConnection
from app.modules.ai_usage.public import AIFeatureDisabledError
from app.modules.ai_usage.service import UsageService
from app.modules.billing.service import BillingService
from tests.conftest import Account, bearer, login

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


@pytest.fixture
def billing(app: FastAPI) -> Iterator[BillingService]:
    service: BillingService = app.state.container.resolve(BillingService)
    service.enabled = True
    yield service
    service.enabled = False


async def _request_upgrade(
    client: httpx.AsyncClient, token: str, plan: str = "starter"
) -> httpx.Response:
    return await client.post(
        "/billing/requests",
        data={
            "plan_key": plan,
            "payment_method": "JazzCash",
            "transaction_ref": "TX-12345",
            "note": "Paid today",
        },
        files={"proof": ("receipt.png", PNG, "image/png")},
        headers=bearer(token),
    )


async def test_free_plan_hides_and_blocks_paid_features(
    app: FastAPI, client: httpx.AsyncClient, user_account: Account, billing: BillingService
) -> None:
    token = await login(client, user_account)
    me = (await client.get("/billing/me", headers=bearer(token))).json()
    assert me["enforced"] is True and me["subscription"]["plan"]["key"] == "free"
    assert me["subscription"]["features"] == ["applications", "cv_studio"]
    assert me["usage"]["ai_enabled"] is False and me["usage"]["plan_name"] == "Free"

    for method, url in (("get", "/email/messages"), ("get", "/connections")):
        response = await client.request(method, url, headers=bearer(token))
        assert response.status_code == 403, url
        assert response.json()["error"]["code"] == "feature_not_enabled"
    assert (await client.get("/applications", headers=bearer(token))).status_code == 200

    usage: UsageService = app.state.container.resolve(UsageService)
    with pytest.raises(AIFeatureDisabledError) as blocked:
        await usage.check(user_account.id, "cv_parse")
    assert blocked.value.code == "ai_not_enabled"


async def test_admins_are_unrestricted(
    client: httpx.AsyncClient, admin_account: Account, billing: BillingService
) -> None:
    token = await login(client, admin_account)
    me = (await client.get("/billing/me", headers=bearer(token))).json()
    assert me["subscription"]["unrestricted"] is True and me["usage"]["ai_enabled"] is True
    assert (await client.get("/connections", headers=bearer(token))).status_code == 200


async def test_upgrade_request_approval_activates_plan_and_limits(
    client: httpx.AsyncClient,
    user_account: Account,
    admin_account: Account,
    billing: BillingService,
) -> None:
    token = await login(client, user_account)
    info = (await client.get("/billing/payment-info", headers=bearer(token))).json()
    assert info["currency"] == "PKR" and "JazzCash" in [m["name"] for m in info["methods"]]

    created = await _request_upgrade(client, token)
    assert created.status_code == 201, created.text
    request = created.json()
    assert request["status"] == "pending" and request["amount"] == 1500
    assert (await _request_upgrade(client, token)).status_code == 409, "one pending at a time"
    own_proof = await client.get(f"/billing/requests/{request['id']}/proof", headers=bearer(token))
    assert own_proof.content == PNG

    admin = await login(client, admin_account)
    count = (
        await client.get("/admin/billing/requests/pending-count", headers=bearer(admin))
    ).json()
    assert count == {"pending": 1}
    listed = (
        await client.get("/admin/billing/requests?status=pending", headers=bearer(admin))
    ).json()
    assert listed[0]["user_email"] == user_account.email
    proof = await client.get(
        f"/admin/billing/requests/{request['id']}/proof", headers=bearer(admin)
    )
    assert proof.content == PNG and proof.headers["content-type"] == "image/png"

    approved = await client.post(
        f"/admin/billing/requests/{request['id']}/approve",
        json={"note": "Payment received"},
        headers=bearer(admin),
    )
    assert approved.status_code == 200 and approved.json()["status"] == "approved"

    me = (await client.get("/billing/me", headers=bearer(token))).json()
    sub = me["subscription"]
    assert (
        sub["plan"]["key"] == "starter" and "ai" in sub["features"] and "email" in sub["features"]
    )
    expires = datetime.fromisoformat(sub["expires_at"].replace("Z", "+00:00"))
    assert timedelta(days=29) < expires - datetime.now(timezone.utc) <= timedelta(days=30)
    daily = next(p for p in me["usage"]["periods"] if p["period"] == "day")
    assert me["usage"]["ai_enabled"] is True and daily["token_limit"] == 150000
    assert (await client.get("/email/messages", headers=bearer(token))).status_code == 200
    assert me["pending_request"] is None


async def test_reject_needs_reason_and_user_can_cancel(
    client: httpx.AsyncClient,
    user_account: Account,
    admin_account: Account,
    billing: BillingService,
) -> None:
    token = await login(client, user_account)
    request = (await _request_upgrade(client, token, "pro")).json()
    admin = await login(client, admin_account)
    no_reason = await client.post(
        f"/admin/billing/requests/{request['id']}/reject", json={}, headers=bearer(admin)
    )
    assert no_reason.status_code == 422
    rejected = await client.post(
        f"/admin/billing/requests/{request['id']}/reject",
        json={"note": "Transaction ID not found"},
        headers=bearer(admin),
    )
    assert rejected.json()["admin_note"] == "Transaction ID not found"

    again = (await _request_upgrade(client, token, "pro")).json()
    cancelled = await client.post(f"/billing/requests/{again['id']}/cancel", headers=bearer(token))
    assert cancelled.json()["status"] == "cancelled"
    history = (await client.get("/billing/requests", headers=bearer(token))).json()
    assert [r["status"] for r in history] == ["cancelled", "rejected"]

    bad = await client.post(
        "/billing/requests",
        data={"plan_key": "pro", "payment_method": "JazzCash", "transaction_ref": "TX-9"},
        files={"proof": ("receipt.exe", b"MZ", "application/octet-stream")},
        headers=bearer(token),
    )
    assert bad.json()["error"]["code"] == "invalid_proof_type"


async def test_admin_overrides_features_and_expiry_falls_back(
    app: FastAPI,
    client: httpx.AsyncClient,
    user_account: Account,
    admin_account: Account,
    billing: BillingService,
) -> None:
    admin = await login(client, admin_account)
    updated = await client.put(
        f"/admin/billing/users/{user_account.id}",
        json={"plan_key": "free", "feature_overrides": {"ai": True, "cv_studio": False}},
        headers=bearer(admin),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["features"] == ["ai", "applications"]
    token = await login(client, user_account)
    assert (await client.get("/cv/templates", headers=bearer(token))).status_code == 403
    me = (await client.get("/billing/me", headers=bearer(token))).json()
    assert me["usage"]["ai_enabled"] is True

    await client.put(
        f"/admin/billing/users/{user_account.id}",
        json={"plan_key": "pro", "expires_at": "2020-01-01T00:00:00Z"},
        headers=bearer(admin),
    )
    sub = (await client.get("/billing/me", headers=bearer(token))).json()["subscription"]
    assert sub["expired"] is True and sub["plan"]["key"] == "free"

    plans = (await client.get("/admin/billing/plans", headers=bearer(admin))).json()
    free = next(p for p in plans if p["key"] == "free")
    body = {k: free[k] for k in free if k not in ("key", "currency", "updated_at")}
    refused = await client.put(
        "/admin/billing/plans/free", json={**body, "is_default": False}, headers=bearer(admin)
    )
    assert refused.json()["error"]["code"] == "default_plan_required"
    audit = app.state.container.resolve(MongoConnection).db["audit_logs"]
    assert await audit.count_documents({"action": "billing.subscription_set"}) == 2


async def test_billing_admin_requires_permission(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    assert (await client.get("/admin/billing/plans", headers=bearer(token))).status_code == 403
