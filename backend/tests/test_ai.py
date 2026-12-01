from datetime import date, timedelta

import httpx
import pytest
from fastapi import FastAPI
from pydantic import BaseModel

from app.core.db import MongoConnection
from app.modules.ai.config_service import AIConfigService, PromptInput
from app.modules.ai.models import RouteSettings
from app.modules.ai.public import AIOutputInvalidError
from app.modules.ai.schema import strict_json_schema
from app.modules.ai.service import AIService
from app.modules.ai_usage.models import QuotaLimits
from app.modules.ai_usage.public import AIFeatureDisabledError, AIQuotaExceededError
from app.modules.ai_usage.service import PricingInput, UsageFilters, UsageService
from tests.conftest import Account, bearer, login
from tests.fakes import FAKE_MODEL, FAKE_PROVIDER, FakeProvider


class Greeting(BaseModel):
    message: str
    score: int
    tags: list[str]
    note: str | None = None


@pytest.fixture
async def ai(app: FastAPI) -> AIService:
    container = app.state.container
    config: AIConfigService = container.resolve(AIConfigService)
    await config.update_route(
        "admin_test",
        RouteSettings(provider=FAKE_PROVIDER, model=FAKE_MODEL, max_tokens=500, effort="low"),
    )
    usage: UsageService = container.resolve(UsageService)
    await usage.set_pricing(
        PricingInput(
            provider=FAKE_PROVIDER,
            model=FAKE_MODEL,
            input_per_mtok=1.0,
            output_per_mtok=10.0,
            cache_write_per_mtok=1.25,
            cache_read_per_mtok=0.1,
        )
    )
    return container.resolve(AIService)


def _logs(app: FastAPI):  # type: ignore[no-untyped-def]
    return app.state.container.resolve(MongoConnection).db["ai_usage_logs"]


def test_strict_schema_requires_every_property_and_forbids_extras() -> None:
    schema = strict_json_schema(Greeting)
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"message", "score", "tags", "note"}
    assert "title" not in schema and "default" not in str(schema)


async def test_structured_run_logs_usage_and_cost(
    app: FastAPI, ai: AIService, user_account: Account
) -> None:
    FakeProvider.script('{"message": "hi", "score": 3, "tags": ["a"], "note": null}')
    result = await ai.run(
        feature="admin_test",
        user_id=user_account.id,
        prompt_key="admin_test",
        variables={"message": "hello"},
        output=Greeting,
        cached_context="PROFILE",
    )
    assert result.data == Greeting(message="hi", score=3, tags=["a"])
    expected_cost = (1000 * 1.0 + 500 * 10.0 + 200 * 0.1) / 1_000_000
    assert result.cost_usd == pytest.approx(expected_cost)

    request = FakeProvider.requests[0]
    assert request.json_schema is not None and request.effort == "low"
    assert [b.cache for b in request.system] == [False, True], "profile context is the cached block"

    log = await _logs(app).find_one({"user_id": user_account.id})
    assert log is not None
    assert (log["status"], log["feature"], log["input_tokens"]) == ("success", "admin_test", 1000)
    assert "prompt" not in log, "payloads are not stored unless enabled"


async def test_invalid_output_is_retried_then_fails(
    app: FastAPI, ai: AIService, user_account: Account
) -> None:
    FakeProvider.script("not json", '{"message": "ok", "score": 1, "tags": [], "note": null}')
    result = await ai.run(
        feature="admin_test",
        user_id=user_account.id,
        prompt_key="admin_test",
        variables={"message": "x"},
        output=Greeting,
    )
    assert result.data is not None and result.data.message == "ok"
    assert len(FakeProvider.requests[1].messages) == 3, "retry carries the failed answer + errors"
    statuses = [
        d["status"] async for d in _logs(app).find({"user_id": user_account.id}).sort("created_at")
    ]
    assert statuses == ["error", "success"]

    FakeProvider.script("bad", "still bad")
    with pytest.raises(AIOutputInvalidError):
        await ai.run(
            feature="admin_test",
            user_id=user_account.id,
            prompt_key="admin_test",
            variables={"message": "x"},
            output=Greeting,
        )


async def test_cache_hit_skips_provider(app: FastAPI, ai: AIService, user_account: Account) -> None:
    FakeProvider.script('{"message": "cached", "score": 2, "tags": [], "note": null}')
    kwargs = dict(
        feature="admin_test",
        user_id=user_account.id,
        prompt_key="admin_test",
        variables={"message": "x"},
        output=Greeting,
        cache_key={"job": "j1", "profile": 3},
    )
    first = await ai.run(**kwargs)  # type: ignore[arg-type]
    second = await ai.run(**kwargs)  # type: ignore[arg-type]
    assert not first.cached and second.cached
    assert second.data == first.data
    assert len(FakeProvider.requests) == 1
    assert await _logs(app).count_documents({"status": "cache_hit"}) == 1


async def test_quota_blocks_calls_and_feature_flags(
    app: FastAPI, ai: AIService, user_account: Account
) -> None:
    usage: UsageService = app.state.container.resolve(UsageService)
    await usage.set_user_override(user_account.id, QuotaLimits(daily_tokens=1500, warn_ratio=0.5))
    FakeProvider.script("hello")
    first = await ai.run(
        feature="admin_test",
        user_id=user_account.id,
        prompt_key="admin_test",
        variables={"message": "x"},
    )
    assert first.quota_warning is False
    status = await usage.status_for(user_account.id)
    assert status.warning and not status.allowed
    with pytest.raises(AIQuotaExceededError):
        await ai.run(
            feature="admin_test",
            user_id=user_account.id,
            prompt_key="admin_test",
            variables={"message": "x"},
        )

    await usage.set_user_override(
        user_account.id, QuotaLimits(warn_ratio=0.8, disabled_features=["admin_test"])
    )
    with pytest.raises(AIFeatureDisabledError):
        await ai.run(
            feature="admin_test",
            user_id=user_account.id,
            prompt_key="admin_test",
            variables={"message": "x"},
        )


async def test_rollup_and_summary_agree(app: FastAPI, ai: AIService, user_account: Account) -> None:
    usage: UsageService = app.state.container.resolve(UsageService)
    FakeProvider.script("a", "b")
    for _ in range(2):
        await ai.run(
            feature="admin_test",
            user_id=user_account.id,
            prompt_key="admin_test",
            variables={"message": "x"},
        )
    await usage.rollup()
    await usage.rollup()
    today = date.today()
    rows = await usage.summary(
        today - timedelta(days=1), today, ["feature", "model"], UsageFilters()
    )
    assert len(rows) == 1
    assert rows[0].requests == 2 and rows[0].input_tokens == 2000
    daily = app.state.container.resolve(MongoConnection).db["ai_usage_daily"]
    assert await daily.count_documents({}) == 1, "rollup is idempotent"


async def test_admin_usage_endpoints(
    client: httpx.AsyncClient,
    app: FastAPI,
    ai: AIService,
    admin_account: Account,
    user_account: Account,
) -> None:
    FakeProvider.script("a")
    await ai.run(
        feature="admin_test",
        user_id=user_account.id,
        prompt_key="admin_test",
        variables={"message": "x"},
    )
    token = await login(client, admin_account)
    today = date.today().isoformat()
    params = {"date_from": today, "date_to": today, "group_by": "user_id,feature"}
    summary = (
        await client.get("/admin/ai-usage/summary", params=params, headers=bearer(token))
    ).json()
    assert summary["rows"][0]["user_email"] == user_account.email
    assert summary["totals"]["requests"] == 1

    csv = await client.get(
        "/admin/ai-usage/export", params={**params, "format": "csv"}, headers=bearer(token)
    )
    assert csv.headers["content-type"].startswith("text/csv")
    assert user_account.email in csv.text

    pdf = await client.get(
        "/admin/ai-usage/export", params={**params, "format": "pdf"}, headers=bearer(token)
    )
    assert pdf.content.startswith(b"%PDF-")

    user_token = await login(client, user_account)
    assert (
        await client.get("/admin/ai-usage/summary", params=params, headers=bearer(user_token))
    ).status_code == 403
    mine = (await client.get("/ai-usage/me", headers=bearer(user_token))).json()
    assert mine["periods"][0]["requests"] == 1


async def test_prompt_seed_follows_files_until_an_admin_edits(app: FastAPI, tmp_path) -> None:  # type: ignore[no-untyped-def]
    config: AIConfigService = app.state.container.resolve(AIConfigService)
    (tmp_path / "index.json").write_text(
        '[{"key": "probe", "description": "d", "system_file": "s.md", "user_file": "u.md"}]',
        "utf-8",
    )
    (tmp_path / "s.md").write_text("system v1", "utf-8")
    (tmp_path / "u.md").write_text("user", "utf-8")
    config._prompts_dir = tmp_path
    await config.seed()
    await config.seed()
    assert [p.version for p in await config.prompt_versions("probe")] == [1]

    (tmp_path / "s.md").write_text("system v2", "utf-8")
    await config.seed()
    active = (await config.render("probe", {})).system
    assert active == "system v2"

    await config.save_prompt(
        "probe", PromptInput(description="d", system="admin text", user="user")
    )
    (tmp_path / "s.md").write_text("system v3", "utf-8")
    await config.seed()
    assert (
        await config.render("probe", {})
    ).system == "admin text", "admin edits are never overwritten"


async def test_admin_stores_api_key_encrypted_and_ai_uses_it(
    app: FastAPI, client: httpx.AsyncClient, admin_account: Account, ai: AIService
) -> None:
    token = await login(client, admin_account)
    listed = (await client.get("/admin/ai/credentials", headers=bearer(token))).json()
    assert {c["provider"] for c in listed} >= {"anthropic", FAKE_PROVIDER}

    saved = await client.put(
        f"/admin/ai/credentials/{FAKE_PROVIDER}",
        json={"api_key": "sk-test-1234567890abcd"},
        headers=bearer(token),
    )
    assert saved.status_code == 200, saved.text
    view = saved.json()
    assert view["source"] == "database" and view["masked_key"] == "sk-test…abcd"
    assert "1234567890" not in saved.text
    stored = (
        await app.state.container.resolve(MongoConnection)
        .db["ai_provider_credentials"]
        .find_one({"provider": FAKE_PROVIDER})
    )
    assert stored["api_key"] != "sk-test-1234567890abcd"

    FakeProvider.script("hello")
    await client.post("/admin/ai/test", json={"message": "hi"}, headers=bearer(token))
    assert (await ai.provider(FAKE_PROVIDER)).api_key == "sk-test-1234567890abcd"  # type: ignore[attr-defined]

    await client.put(
        f"/admin/ai/credentials/{FAKE_PROVIDER}",
        json={"api_key": "sk-test-rotated-99999999"},
        headers=bearer(token),
    )
    assert (await ai.provider(FAKE_PROVIDER)).api_key == "sk-test-rotated-99999999"  # type: ignore[attr-defined]

    removed = (
        await client.delete(f"/admin/ai/credentials/{FAKE_PROVIDER}", headers=bearer(token))
    ).json()
    assert removed["source"] == "none" and removed["masked_key"] is None
    audit = (await client.get("/admin/audit-logs", headers=bearer(token))).json()
    actions = [e["action"] for e in audit["items"]]
    assert "ai.api_key_updated" in actions and "ai.api_key_removed" in actions


async def test_api_keys_need_admin(client: httpx.AsyncClient, user_account: Account) -> None:
    token = await login(client, user_account)
    response = await client.get("/admin/ai/credentials", headers=bearer(token))
    assert response.status_code == 403
