import httpx

from tests.conftest import Account, bearer, login
from tests.test_assistant import _key, _mcp
from tests.test_email import ACCOUNT, transports  # noqa: F401  (fixture)


async def _activity(client: httpx.AsyncClient, token: str, **params: str) -> list[dict]:  # type: ignore[type-arg]
    response = await client.get("/activity", params=params, headers=bearer(token))
    assert response.status_code == 200, response.text
    return list(response.json()["items"])


async def test_sent_and_failed_emails_are_in_my_activity(
    client: httpx.AsyncClient,
    user_account: Account,
    transports: tuple,  # type: ignore[type-arg]  # noqa: F811
) -> None:
    token = await login(client, user_account)
    await client.put("/email/account", json=ACCOUNT, headers=bearer(token))
    draft = (
        await client.post(
            "/email/messages",
            json={"to": [{"email": "hr@acme.com"}], "subject": "PHP role", "body": "Hello"},
            headers=bearer(token),
        )
    ).json()
    sender, _ = transports
    sender.fail_with = "Could not connect"
    await client.post(
        f"/email/messages/{draft['id']}/send", json={"confirm": True}, headers=bearer(token)
    )
    sender.fail_with = None
    await client.post(
        f"/email/messages/{draft['id']}/send", json={"confirm": True}, headers=bearer(token)
    )

    emails = await _activity(client, token, category="email")
    assert [e["action"] for e in emails] == ["email.sent", "email.failed"]
    sent = emails[0]
    assert sent["target_id"] == draft["id"]
    assert sent["changes"]["to"] == ["hr@acme.com"]
    assert sent["changes"]["subject"] == "PHP role"
    assert sent["changes"]["source"] == "app"
    assert emails[1]["changes"]["error"] == "Could not connect"


async def test_agent_changes_are_logged_with_their_source_and_only_for_me(
    client: httpx.AsyncClient, user_account: Account, admin_account: Account
) -> None:
    token = await login(client, user_account)
    key = await _key(client, token, "write")
    await _mcp(
        client,
        key,
        "tools/call",
        {"name": "add_application", "arguments": {"title": "Laravel Dev", "company": "Beta"}},
    )
    await _mcp(client, key, "tools/call", {"name": "list_applications", "arguments": {}})

    mine = await _activity(client, token)
    actions = [e["action"] for e in mine]
    assert actions[:3] == ["agent.tool_call", "application.created", "access.key_created"]
    tool, created = mine[0], mine[1]
    assert tool["changes"]["tool"] == "add_application" and tool["changes"]["ok"] is True
    assert tool["changes"]["source"] == "mcp" and created["changes"]["source"] == "mcp"
    assert created["changes"]["company"] == "Beta"
    assert "list_applications" not in str(mine), "read-only tool calls are not logged"
    assert set(mine[2]["changes"]) == {"source", "name", "scope", "prefix"}, "no key secret"

    assert [e["action"] for e in await _activity(client, token, source="mcp")] == [
        "agent.tool_call",
        "application.created",
    ]
    other = await login(client, admin_account)
    assert await _activity(client, other) == []


async def test_activity_needs_sign_in(client: httpx.AsyncClient) -> None:
    assert (await client.get("/activity")).status_code == 401


async def test_applications_filter_by_platform(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    for title, platform in (("PHP Dev", "indeed"), ("Laravel Dev", "indeed"), ("MERN", "upwork")):
        created = await client.post(
            "/applications",
            json={"job": {"title": title, "company": "Acme"}, "platform": platform},
            headers=bearer(token),
        )
        assert created.status_code == 201, created.text

    counts = await client.get("/applications/platforms", headers=bearer(token))
    assert counts.json() == {"indeed": 2, "upwork": 1}

    listed = await client.get("/applications", params={"platform": "upwork"}, headers=bearer(token))
    assert [a["job"]["title"] for a in listed.json()["items"]] == ["MERN"]

    board = (
        await client.get(
            "/applications/board", params={"platform": "indeed"}, headers=bearer(token)
        )
    ).json()
    assert sorted(a["job"]["title"] for col in board.values() for a in col) == [
        "Laravel Dev",
        "PHP Dev",
    ]
