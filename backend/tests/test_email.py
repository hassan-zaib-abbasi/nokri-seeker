import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi import FastAPI

from app.core.db import MongoConnection
from app.modules.ai.config_service import AIConfigService
from app.modules.ai.models import RouteSettings
from app.modules.email.service import EmailService
from app.modules.email.transport.base import IncomingHeader, IncomingMessage
from tests.conftest import Account, bearer, login
from tests.fakes import FAKE_MODEL, FAKE_PROVIDER, FakeProvider, FakeReader, FakeSender
from tests.test_cv import cv_user  # noqa: F401  (fixture)

ACCOUNT = {
    "preset": "gmail",
    "from_name": "Ayesha Siddiqui",
    "from_address": "ayesha@example.com",
    "username": "ayesha@example.com",
    "password": "abcd efgh ijkl mnop",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 465,
    "smtp_security": "ssl",
    "imap_enabled": True,
    "imap_host": "imap.gmail.com",
    "imap_port": 993,
    "signature": "Ayesha Siddiqui\n+92 300 1234567",
}


@pytest.fixture
def transports(app: FastAPI) -> tuple[FakeSender, FakeReader]:
    service: EmailService = app.state.container.resolve(EmailService)
    service.sender, service.reader = FakeSender(), FakeReader()
    return service.sender, service.reader  # type: ignore[return-value]


@pytest.fixture
async def mail_user(app: FastAPI, cv_user: Account) -> Account:  # noqa: F811
    config: AIConfigService = app.state.container.resolve(AIConfigService)
    for feature in ("email_draft", "follow_up_draft"):
        await config.update_route(
            feature,
            RouteSettings(provider=FAKE_PROVIDER, model=FAKE_MODEL, max_tokens=500, effort="low"),
        )
    return cv_user


async def _application(client: httpx.AsyncClient, token: str) -> dict:  # type: ignore[type-arg]
    built = (await client.post("/cv/build", json={"format": "pdf"}, headers=bearer(token))).json()
    app_ = (
        await client.post(
            "/applications",
            json={"job": {"title": "Python Engineer", "company": "Acme"}},
            headers=bearer(token),
        )
    ).json()
    await client.patch(
        f"/applications/{app_['id']}", json={"cv_document_id": built["id"]}, headers=bearer(token)
    )
    return app_  # type: ignore[no-any-return]


async def test_account_password_is_encrypted_and_never_returned(
    client: httpx.AsyncClient, app: FastAPI, user_account: Account, transports: tuple
) -> None:
    token = await login(client, user_account)
    assert (await client.get("/email/account", headers=bearer(token))).json() is None
    saved = (await client.put("/email/account", json=ACCOUNT, headers=bearer(token))).json()
    assert saved["has_password"] is True and "password" not in saved
    stored = await app.state.container.resolve(MongoConnection).db["email_accounts"].find_one({})
    assert stored["password"] != ACCOUNT["password"] and "abcd" not in stored["password"]

    keep = {**ACCOUNT, "password": None, "from_name": "Ayesha S."}
    again = (await client.put("/email/account", json=keep, headers=bearer(token))).json()
    assert again["has_password"] is True and again["from_name"] == "Ayesha S."

    check = (
        await client.post(
            "/email/account/test", json={"send_test_email": True}, headers=bearer(token)
        )
    ).json()
    sender, _ = transports
    assert check == {
        "smtp": "ok",
        "imap": "ok",
        "smtp_error": None,
        "imap_error": None,
        "test_email_sent": True,
    }
    assert sender.verified[0].password == "abcdefghijklmnop", "spaces from Google's format removed"
    assert (await client.get("/email/account", headers=bearer(token))).json()["verified_at"]

    sender.fail_with = "The server rejected the username or app password"
    failed = (await client.post("/email/account/test", json={}, headers=bearer(token))).json()
    assert failed["smtp"] == "failed" and "rejected" in failed["smtp_error"]


async def test_draft_send_requires_consent_and_logs_on_application(
    client: httpx.AsyncClient, mail_user: Account, transports: tuple
) -> None:
    token = await login(client, mail_user)
    await client.put("/email/account", json=ACCOUNT, headers=bearer(token))
    app_ = await _application(client, token)
    FakeProvider.script(
        json.dumps(
            {
                "subject": "Application: Python Engineer",
                "body": "Hello Acme team,\nI cut latency by 40% at PayFast and led 15 people.",
            }
        )
    )
    draft = await client.post(
        "/email/messages/draft",
        json={
            "application_id": app_["id"],
            "recipient": {"name": "Sara", "email": "sara@acme.com"},
        },
        headers=bearer(token),
    )
    assert draft.status_code == 201, draft.text
    message = draft.json()
    assert message["status"] == "draft" and message["to"][0]["email"] == "sara@acme.com"
    assert len(message["attachment_ids"]) == 1, "the application's CV is attached by default"
    assert [i["code"] for i in message["issues"]] == ["unsupported_number"]
    assert "15" in message["issues"][0]["message"]

    refused = await client.post(
        f"/email/messages/{message['id']}/send", json={"confirm": False}, headers=bearer(token)
    )
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "consent_required"
    sender, _ = transports
    assert sender.sent == []

    sent = (
        await client.post(
            f"/email/messages/{message['id']}/send", json={"confirm": True}, headers=bearer(token)
        )
    ).json()
    assert sent["status"] == "sent" and sent["message_id"].startswith("<")
    out = sender.sent[0]
    assert out.to == [("Sara", "sara@acme.com")] and out.body.endswith("+92 300 1234567")
    assert out.attachments[0].mime == "application/pdf" and out.attachments[0].data.startswith(
        b"%PDF"
    )
    application = (await client.get(f"/applications/{app_['id']}", headers=bearer(token))).json()
    assert application["email_ids"] == [message["id"]]
    assert application["timeline"][-1]["kind"] == "email_sent"
    again = await client.post(
        f"/email/messages/{message['id']}/send", json={"confirm": True}, headers=bearer(token)
    )
    assert again.status_code == 409


async def test_follow_up_threads_and_reply_check_marks_application(
    client: httpx.AsyncClient, mail_user: Account, transports: tuple
) -> None:
    token = await login(client, mail_user)
    await client.put("/email/account", json=ACCOUNT, headers=bearer(token))
    app_ = await _application(client, token)
    first = (
        await client.post(
            "/email/messages",
            json={
                "application_id": app_["id"],
                "to": [{"name": "Sara", "email": "sara@acme.com"}],
                "subject": "Application",
                "body": "Hello",
            },
            headers=bearer(token),
        )
    ).json()
    sent = (
        await client.post(
            f"/email/messages/{first['id']}/send", json={"confirm": True}, headers=bearer(token)
        )
    ).json()

    FakeProvider.script(json.dumps({"subject": "Following up", "body": "Just checking in."}))
    follow = (
        await client.post(
            "/email/messages/draft",
            json={"application_id": app_["id"], "kind": "follow_up"},
            headers=bearer(token),
        )
    ).json()
    assert follow["subject"] == "Re: Application" and follow["to"][0]["email"] == "sara@acme.com"
    assert follow["attachment_ids"] == []
    assert "Application" in FakeProvider.requests[-1].messages[0]["content"]
    await client.post(
        f"/email/messages/{follow['id']}/send", json={"confirm": True}, headers=bearer(token)
    )
    sender, reader = transports
    assert sender.sent[-1].in_reply_to == sent["message_id"]

    later = datetime.now(timezone.utc) + timedelta(minutes=5)
    reply = IncomingMessage(
        header=IncomingHeader(
            uid="7",
            message_id="<reply-1@acme.com>",
            in_reply_to=sent["message_id"],
            references=[sent["message_id"]],
            from_address="sara@acme.com",
            from_name="Sara",
            subject="Re: Application",
            date=later,
        ),
        body="Thanks, can you talk on Monday?",
    )
    unrelated = IncomingMessage(
        header=IncomingHeader(
            uid="8",
            message_id="<news@shop.com>",
            in_reply_to=None,
            references=[],
            from_address="news@shop.com",
            from_name="Shop",
            subject="Sale",
            date=later,
        ),
        body="50% off",
    )
    reader.inbox = [reply, unrelated]
    result = (await client.post("/email/replies/check", headers=bearer(token))).json()
    assert result["new_replies"] == 1 and result["applications"] == [app_["id"]]
    assert (await client.post("/email/replies/check", headers=bearer(token))).json()[
        "new_replies"
    ] == 0, "replies are stored once"

    messages = (
        await client.get(f"/email/messages?application_id={app_['id']}", headers=bearer(token))
    ).json()
    received = [m for m in messages if m["direction"] == "in"]
    assert received[0]["body"].startswith("Thanks") and received[0]["status"] == "received"
    application = (await client.get(f"/applications/{app_['id']}", headers=bearer(token))).json()
    assert application["last_reply_at"] is not None
    assert application["timeline"][-1]["kind"] == "reply_received"
    reminders = (
        await client.get(
            f"/reminders?application_id={app_['id']}&status=pending", headers=bearer(token)
        )
    ).json()
    assert [r for r in reminders if r["kind"] == "follow_up"] == []


async def test_failed_send_is_kept_for_retry(
    client: httpx.AsyncClient, user_account: Account, transports: tuple
) -> None:
    token = await login(client, user_account)
    await client.put("/email/account", json=ACCOUNT, headers=bearer(token))
    draft = (
        await client.post(
            "/email/messages",
            json={"to": [{"email": "hr@acme.com"}], "subject": "Hi", "body": "Hello"},
            headers=bearer(token),
        )
    ).json()
    sender, _ = transports
    sender.fail_with = "Could not connect to smtp.gmail.com:465"
    failed = (
        await client.post(
            f"/email/messages/{draft['id']}/send", json={"confirm": True}, headers=bearer(token)
        )
    ).json()
    assert failed["status"] == "failed" and "Could not connect" in failed["error"]
    sender.fail_with = None
    retried = (
        await client.post(
            f"/email/messages/{draft['id']}/send", json={"confirm": True}, headers=bearer(token)
        )
    ).json()
    assert retried["status"] == "sent" and retried["error"] is None


async def test_sending_needs_an_account(client: httpx.AsyncClient, user_account: Account) -> None:
    token = await login(client, user_account)
    draft = (
        await client.post(
            "/email/messages",
            json={"to": [{"email": "hr@acme.com"}], "subject": "Hi", "body": "Hello"},
            headers=bearer(token),
        )
    ).json()
    response = await client.post(
        f"/email/messages/{draft['id']}/send", json={"confirm": True}, headers=bearer(token)
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "no_email_account"
