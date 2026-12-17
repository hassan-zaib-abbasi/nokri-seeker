from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi import FastAPI

from app.modules.applications.service import ApplicationsService
from tests.conftest import Account, bearer, login
from tests.test_matching import profile_user  # noqa: F401  (fixture)

MANUAL_JOB = {
    "title": "Backend Engineer",
    "company": "Careem",
    "location": "Karachi",
    "url": "https://careem.com/1",
}


async def _create(client: httpx.AsyncClient, token: str, **body: object) -> dict:  # type: ignore[type-arg]
    response = await client.post(
        "/applications", json={"job": MANUAL_JOB, **body}, headers=bearer(token)
    )
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


async def test_applying_logs_timeline_and_schedules_follow_up(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    app_ = await _create(client, token, note="Applied via careers page")
    assert app_["status"] == "applied" and app_["applied_at"] is not None
    assert (
        app_["timeline"][0]["kind"] == "status"
        and app_["notes"][0]["text"] == "Applied via careers page"
    )

    reminders = (await client.get("/reminders", headers=bearer(token))).json()
    assert len(reminders) == 1 and reminders[0]["kind"] == "follow_up"
    due = datetime.fromisoformat(reminders[0]["due_at"].replace("Z", "+00:00"))
    assert timedelta(days=6) < due - datetime.now(timezone.utc) <= timedelta(days=7)
    assert reminders[0]["company"] == "Careem"

    moved = await client.post(
        f"/applications/{app_['id']}/status",
        json={"status": "interviewing", "note": "HR call"},
        headers=bearer(token),
    )
    assert [e["status"] for e in moved.json()["timeline"]] == ["applied", "interviewing"]
    pending = (
        await client.get("/reminders", params={"status": "pending"}, headers=bearer(token))
    ).json()
    assert pending == [], "follow-up dismissed once the process moves on"


async def test_board_search_and_privacy(
    client: httpx.AsyncClient, user_account: Account, admin_account: Account
) -> None:
    token = await login(client, user_account)
    first = await _create(client, token)
    await _create(client, token, job={**MANUAL_JOB, "company": "Systems Ltd"}, status="saved")
    board = (await client.get("/applications/board", headers=bearer(token))).json()
    assert [a["job"]["company"] for a in board["applied"]] == ["Careem"]
    assert [a["job"]["company"] for a in board["saved"]] == ["Systems Ltd"]
    found = (
        await client.get("/applications", params={"search": "systems"}, headers=bearer(token))
    ).json()
    assert found["total"] == 1

    other = await login(client, admin_account)
    assert (
        await client.get(f"/applications/{first['id']}", headers=bearer(other))
    ).status_code == 404
    assert (await client.get("/applications/board", headers=bearer(other))).json()["applied"] == []


async def test_track_from_job_uses_snapshot_and_score(
    client: httpx.AsyncClient,
    app: FastAPI,
    profile_user: Account,  # noqa: F811
) -> None:
    token = await login(client, profile_user)
    items = (
        await client.post("/search", json={"keywords": "python"}, headers=bearer(token))
    ).json()["items"]
    job = items[0]["job"]
    created = (
        await client.post("/applications", json={"job_id": job["id"]}, headers=bearer(token))
    ).json()
    assert (
        created["job"]["title"] == job["title"]
        and created["match_score"] == items[0]["match"]["score"]
    )
    assert created["platform"] in {"remotive", "remoteok", "arbeitnow"}
    duplicate = await client.post(
        "/applications", json={"job_id": job["id"]}, headers=bearer(token)
    )
    assert duplicate.status_code == 409


async def test_export_and_dashboard(client: httpx.AsyncClient, user_account: Account) -> None:
    token = await login(client, user_account)
    created = await _create(client, token)
    await client.post(
        f"/applications/{created['id']}/notes",
        json={"text": "Sent portfolio"},
        headers=bearer(token),
    )
    pdf = await client.get("/applications/export", params={"format": "pdf"}, headers=bearer(token))
    assert pdf.content.startswith(b"%PDF-")
    docx = await client.get(
        "/applications/export", params={"format": "docx"}, headers=bearer(token)
    )
    assert docx.content.startswith(b"PK")

    dashboard = (await client.get("/dashboard", headers=bearer(token))).json()
    assert dashboard["applications_by_status"]["applied"] == 1
    assert dashboard["upcoming_reminders"][0]["kind"] == "follow_up"
    assert dashboard["recent_activity"][0]["company"] == "Careem"
    assert dashboard["profile_completeness"] == 0
    assert "periods" in dashboard["ai_usage"]


async def test_due_reminders_for_notifications(
    app: FastAPI, client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    created = await _create(client, token)
    soon = datetime.now(timezone.utc) + timedelta(hours=1)
    await client.post(
        f"/applications/{created['id']}/reminders",
        json={"kind": "interview", "title": "Interview with Careem", "due_at": soon.isoformat()},
        headers=bearer(token),
    )
    service: ApplicationsService = app.state.container.resolve(ApplicationsService)
    due = await service.due_reminders(datetime.now(timezone.utc) + timedelta(hours=2))
    assert [r.title for _, r in due] == ["Interview with Careem"]
    await service.mark_notified(due[0][1].id)
    assert await service.due_reminders(datetime.now(timezone.utc) + timedelta(hours=2)) == []


@pytest.mark.parametrize("status", ["saved", "applied", "interviewing", "offer", "rejected"])
async def test_every_status_is_accepted(
    client: httpx.AsyncClient, user_account: Account, status: str
) -> None:
    token = await login(client, user_account)
    created = await _create(client, token, status=status)
    assert created["status"] == status


async def test_filter_by_applied_date(client: httpx.AsyncClient, user_account: Account) -> None:
    token = await login(client, user_account)
    await _create(client, token)
    today = datetime.now(timezone.utc).date()
    day = timedelta(days=1)

    async def count(**params: str) -> int:
        listing = await client.get("/applications", params=params, headers=bearer(token))
        assert listing.status_code == 200, listing.text
        return int(listing.json()["total"])

    assert await count() == 1
    assert await count(applied_from=today.isoformat(), applied_to=today.isoformat()) == 1
    assert await count(applied_to=(today - day).isoformat()) == 0, (
        "to-date is inclusive of that day only"
    )
    assert await count(applied_from=(today + day).isoformat()) == 0
    board = await client.get(
        "/applications/board",
        params={"applied_from": (today + day).isoformat()},
        headers=bearer(token),
    )
    assert sum(len(v) for v in board.json().values()) == 0
    bad = await client.get(
        "/applications", params={"applied_from": "17-12-2026"}, headers=bearer(token)
    )
    assert bad.status_code == 422
