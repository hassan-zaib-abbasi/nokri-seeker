import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.modules.ai.public import AITurn
from app.modules.assistant.service import AssistantService
from tests.conftest import Account, bearer, login


async def _mcp(client: httpx.AsyncClient, token: str, method: str, params: Any = None) -> Any:
    response = await client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _key(client: httpx.AsyncClient, token: str, scope: str) -> str:
    created = await client.post(
        "/mcp/keys", json={"name": f"{scope} key", "scope": scope}, headers=bearer(token)
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["token"].startswith("nsk_") and body["key"]["scope"] == scope
    return str(body["token"])


async def test_mcp_handshake_tools_and_calls(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    await client.post(
        "/applications",
        json={"job": {"title": "PHP Developer", "company": "Acme"}, "platform": "email"},
        headers=bearer(token),
    )
    key = await _key(client, token, "write")

    init = await _mcp(client, key, "initialize", {"protocolVersion": "2025-06-18"})
    assert init["result"]["protocolVersion"] == "2025-06-18"
    assert init["result"]["capabilities"]["tools"] == {"listChanged": False}

    note = await client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        headers={"Authorization": f"Bearer {key}"},
    )
    assert note.status_code == 202

    names = {t["name"] for t in (await _mcp(client, key, "tools/list"))["result"]["tools"]}
    assert {"list_applications", "add_application", "send_email", "start_auto_apply"} <= names

    listed = await _mcp(
        client, key, "tools/call", {"name": "list_applications", "arguments": {"search": "PHP"}}
    )
    assert listed["result"]["isError"] is False
    assert '"company": "Acme"' in listed["result"]["content"][0]["text"]

    added = await _mcp(
        client,
        key,
        "tools/call",
        {"name": "add_application", "arguments": {"title": "Laravel Dev", "company": "Beta"}},
    )
    assert added["result"]["isError"] is False
    apps = await client.get("/applications", headers=bearer(token))
    assert apps.json()["total"] == 2

    unconfirmed = await _mcp(
        client,
        key,
        "tools/call",
        {"name": "send_email", "arguments": {"message_id": "x", "confirm": False}},
    )
    assert unconfirmed["result"]["isError"] is True

    unknown = await _mcp(client, key, "tools/call", {"name": "nope", "arguments": {}})
    assert unknown["error"]["code"] == -32602


async def test_read_only_key_and_revocation(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    key = await _key(client, token, "read")
    names = {t["name"] for t in (await _mcp(client, key, "tools/list"))["result"]["tools"]}
    assert "list_applications" in names and "add_application" not in names
    blocked = await _mcp(
        client,
        key,
        "tools/call",
        {"name": "add_application", "arguments": {"title": "X", "company": "Y"}},
    )
    assert blocked["result"]["isError"] is True

    keys = await client.get("/mcp/keys", headers=bearer(token))
    key_id = keys.json()[0]["id"]
    assert (await client.delete(f"/mcp/keys/{key_id}", headers=bearer(token))).status_code == 204
    revoked = await client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        headers={"Authorization": f"Bearer {key}"},
    )
    assert revoked.status_code == 401
    missing = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert missing.status_code == 401


async def test_mcp_info_lists_endpoint_and_tools(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    info = (await client.get("/mcp/info", headers=bearer(token))).json()
    assert info["endpoint"].endswith("/mcp")
    assert any(t["name"] == "send_email" and t["destructive"] for t in info["tools"])


async def test_personal_ai_settings_shape_the_agent(
    client: httpx.AsyncClient, user_account: Account, app: FastAPI
) -> None:
    seen: dict[str, Any] = {}

    class CapturingAI:
        async def converse(self, **kwargs: Any) -> AITurn:
            seen.update(kwargs)
            return _turn([{"type": "text", "text": "ok"}], "end_turn")

    app.state.container.resolve(AssistantService)._ai = CapturingAI()
    token = await login(client, user_account)
    defaults = (await client.get("/assistant/settings", headers=bearer(token))).json()
    assert defaults["instructions"] == "" and defaults["model_tier"] == "writing"
    saved = await client.put(
        "/assistant/settings",
        json={
            "instructions": "Reply in Urdu. Prefer PHP jobs.",
            "model_tier": "bulk",
            "effort": "low",
        },
        headers=bearer(token),
    )
    assert saved.status_code == 200, saved.text
    assert (
        saved.json()["model"]
        == app.state.container.resolve(AssistantService)._settings.AI_MODEL_BULK
    )

    thread = (await client.post("/assistant/threads", headers=bearer(token))).json()
    await client.post(
        f"/assistant/threads/{thread['id']}/messages", json={"text": "hi"}, headers=bearer(token)
    )
    await _wait_idle(client, token, thread["id"])
    assert "Reply in Urdu. Prefer PHP jobs." in seen["system"]
    assert seen["system"].index("You are the Nokri Seeker assistant") < seen["system"].index(
        "Reply in Urdu"
    )
    assert seen["effort"] == "low" and seen["model"] == saved.json()["model"]

    bad = await client.put(
        "/assistant/settings", json={"model_tier": "claude-mythos"}, headers=bearer(token)
    )
    assert bad.status_code == 422


class ScriptedAI:
    """Plays a fixed sequence of model turns and records what it was sent."""

    def __init__(self, turns: list[AITurn]) -> None:
        self.turns = turns
        self.calls: list[list[dict[str, Any]]] = []

    async def converse(self, **kwargs: Any) -> AITurn:
        self.calls.append([dict(m) for m in kwargs["messages"]])
        return self.turns.pop(0)


def _turn(content: list[dict[str, Any]], stop: str) -> AITurn:
    text = "".join(b.get("text", "") for b in content if b["type"] == "text")
    return AITurn(content, text, stop, "test-model", 0.001, False)


@pytest.fixture
def scripted(app: FastAPI) -> ScriptedAI:
    ai = ScriptedAI(
        [
            _turn(
                [
                    {"type": "thinking", "thinking": "", "signature": "sig"},
                    {"type": "text", "text": "Let me record that."},
                    {
                        "type": "tool_use",
                        "id": "tu_1",
                        "name": "add_application",
                        "input": {"title": "PHP Developer", "company": "Arete", "channel": "email"},
                    },
                ],
                "tool_use",
            ),
            _turn([{"type": "text", "text": "Recorded Arete in your tracker."}], "end_turn"),
        ]
    )
    service = app.state.container.resolve(AssistantService)
    service._ai = ai
    return ai


async def _wait_idle(client: httpx.AsyncClient, token: str, thread_id: str) -> dict[str, Any]:
    for _ in range(50):
        body: dict[str, Any] = (
            await client.get(f"/assistant/threads/{thread_id}", headers=bearer(token))
        ).json()
        if body["status"] != "working":
            return body
        await asyncio.sleep(0.05)
    raise AssertionError("assistant did not finish")


async def test_chat_agent_runs_tools_and_logs(
    client: httpx.AsyncClient, user_account: Account, scripted: ScriptedAI
) -> None:
    token = await login(client, user_account)
    thread = (await client.post("/assistant/threads", headers=bearer(token))).json()
    posted = await client.post(
        f"/assistant/threads/{thread['id']}/messages",
        json={"text": "I emailed Arete for a PHP role, please track it"},
        headers=bearer(token),
    )
    assert posted.status_code == 202, posted.text
    done = await _wait_idle(client, token, thread["id"])

    assert done["status"] == "idle", done
    assert done["title"].startswith("I emailed Arete")
    kinds = [e["kind"] for e in done["events"]]
    assert kinds == ["user", "assistant", "tool_call", "tool_result", "assistant"]
    assert done["cost_usd"] == pytest.approx(0.002)

    second_call = scripted.calls[1]
    assert second_call[1]["content"][0] == {"type": "thinking", "thinking": "", "signature": "sig"}
    assert second_call[2]["content"][0]["type"] == "tool_result"
    assert second_call[2]["content"][0]["tool_use_id"] == "tu_1"

    apps = (await client.get("/applications", headers=bearer(token))).json()
    assert [a["job"]["company"] for a in apps["items"]] == ["Arete"]

    listed = (await client.get("/assistant/threads", headers=bearer(token))).json()
    assert listed[0]["id"] == thread["id"]


async def test_chat_rejects_second_message_while_working(
    client: httpx.AsyncClient, user_account: Account, app: FastAPI
) -> None:
    gate = asyncio.Event()

    class SlowAI:
        async def converse(self, **_: Any) -> AITurn:
            await gate.wait()
            return _turn([{"type": "text", "text": "done"}], "end_turn")

    app.state.container.resolve(AssistantService)._ai = SlowAI()
    token = await login(client, user_account)
    thread = (await client.post("/assistant/threads", headers=bearer(token))).json()
    url = f"/assistant/threads/{thread['id']}/messages"
    assert (await client.post(url, json={"text": "one"}, headers=bearer(token))).status_code == 202
    busy = await client.post(url, json={"text": "two"}, headers=bearer(token))
    assert busy.status_code == 409
    gate.set()
    done = await _wait_idle(client, token, thread["id"])
    assert done["status"] == "idle"
