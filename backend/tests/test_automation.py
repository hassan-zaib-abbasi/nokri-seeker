import asyncio
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from app.modules.automation.public import ScreenerAnswers
from app.modules.automation.runner import ApplyResult, BoardAccessError, Contact, JobCard
from app.modules.automation.service import AutomationService
from tests.conftest import Account, bearer, login

CARDS = [
    JobCard(
        external_id="aaa111",
        title="PHP Developer",
        company="Acme",
        url="https://pk.indeed.com/viewjob?jk=aaa111",
        easy_apply=True,
        salary="Rs 250,000 a month",
    ),
    JobCard(
        external_id="bbb222",
        title="MERN Stack Developer",
        company="Beta",
        url="https://pk.indeed.com/viewjob?jk=bbb222",
        easy_apply=True,
    ),
    JobCard(
        external_id="ccc333",
        title="PHP Intern",
        company="Gamma",
        url="https://pk.indeed.com/viewjob?jk=ccc333",
        easy_apply=True,
    ),
    JobCard(
        external_id="ddd444",
        title="Laravel Developer",
        company="Delta",
        url="https://pk.indeed.com/viewjob?jk=ddd444",
        easy_apply=False,
    ),
]


class FakeRunner:
    def __init__(self, outcome: str = "applied") -> None:
        self.outcome = outcome
        self.applied: list[tuple[str, bool, str | None]] = []
        self.closed = False

    async def search(
        self, keywords: str, location: str, radius_km: int, pages: int
    ) -> list[JobCard]:
        return CARDS

    async def apply(
        self,
        card: JobCard,
        cv_path: Path | None,
        answers: ScreenerAnswers,
        contact: Contact,
        submit: bool,
    ) -> ApplyResult:
        self.applied.append((card.external_id, submit, cv_path.name if cv_path else None))
        if self.outcome == "needs_input":
            return ApplyResult("needs_input", "questions", ["What is your CNIC?"])
        return ApplyResult("applied") if submit else ApplyResult("ready", "dry run")

    async def close(self) -> None:
        self.closed = True


class FakeProvider:
    def __init__(self, runner: FakeRunner) -> None:
        self.runner = runner
        self.urls: list[str] = []

    async def open(self, cdp_url: str) -> FakeRunner:
        self.urls.append(cdp_url)
        return self.runner


@pytest.fixture
def fake_runner(app: FastAPI) -> FakeRunner:
    runner = FakeRunner()
    service = app.state.container.resolve(AutomationService)
    service._provider = FakeProvider(runner)
    return runner


async def _wait_for_run(client: httpx.AsyncClient, token: str, run_id: str) -> dict:  # type: ignore[type-arg]
    for _ in range(50):
        response = await client.get(f"/automation/runs/{run_id}", headers=bearer(token))
        assert response.status_code == 200, response.text
        body: dict = response.json()  # type: ignore[type-arg]
        if body["status"] not in ("queued", "running"):
            return body
        await asyncio.sleep(0.1)
    raise AssertionError("run did not finish")


async def _upload_cv(client: httpx.AsyncClient, token: str) -> str:
    response = await client.post(
        "/documents",
        files={"file": ("php.txt", b"PHP developer CV", "text/plain")},
        data={"kind": "cv"},
        headers=bearer(token),
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


RULE = {
    "name": "PHP near me",
    "keywords": ["php developer"],
    "skip_keywords": ["intern"],
    "location": "Islamabad",
    "apply_mode": "auto_submit",
    "answers": {"years_experience": 3, "expected_salary": "250000"},
}


async def test_rules_crud(client: httpx.AsyncClient, user_account: Account) -> None:
    token = await login(client, user_account)
    created = await client.post("/automation/rules", json=RULE, headers=bearer(token))
    assert created.status_code == 201, created.text
    rule_id = created.json()["id"]
    assert created.json()["answers"]["years_experience"] == 3

    listed = await client.get("/automation/rules", headers=bearer(token))
    assert [r["id"] for r in listed.json()] == [rule_id]

    updated = await client.put(
        f"/automation/rules/{rule_id}", json={**RULE, "name": "Renamed"}, headers=bearer(token)
    )
    assert updated.status_code == 200 and updated.json()["name"] == "Renamed"

    missing_cv = await client.post(
        "/automation/rules",
        json={**RULE, "cv_document_id": "000000000000000000000000"},
        headers=bearer(token),
    )
    assert missing_cv.status_code == 404

    deleted = await client.delete(f"/automation/rules/{rule_id}", headers=bearer(token))
    assert deleted.status_code == 204
    assert (await client.get("/automation/rules", headers=bearer(token))).json() == []


async def test_settings_roundtrip(client: httpx.AsyncClient, user_account: Account) -> None:
    token = await login(client, user_account)
    defaults = await client.get("/automation/settings", headers=bearer(token))
    assert defaults.status_code == 200 and defaults.json()["applied_today"] == 0
    saved = await client.put(
        "/automation/settings",
        json={"cdp_url": "http://127.0.0.1:9333", "daily_cap": 4},
        headers=bearer(token),
    )
    assert saved.status_code == 200
    assert saved.json()["cdp_url"] == "http://127.0.0.1:9333" and saved.json()["daily_cap"] == 4


async def test_auto_submit_run_applies_and_records_applications(
    client: httpx.AsyncClient, user_account: Account, fake_runner: FakeRunner
) -> None:
    token = await login(client, user_account)
    cv_id = await _upload_cv(client, token)
    rule = await client.post(
        "/automation/rules", json={**RULE, "cv_document_id": cv_id}, headers=bearer(token)
    )
    assert rule.status_code == 201, rule.text

    started = await client.post("/automation/runs", json={}, headers=bearer(token))
    assert started.status_code == 202, started.text
    run = await _wait_for_run(client, token, started.json()["id"])

    assert run["status"] == "completed", run["log"]
    decisions = {item["external_id"]: item["decision"] for item in run["items"]}
    assert decisions == {
        "aaa111": "applied",
        "bbb222": "applied",
        "ccc333": "skipped",
        "ddd444": "skipped",
    }
    assert run["stats"]["applied"] == 2 and run["stats"]["skipped"] == 2
    assert [a[0] for a in fake_runner.applied] == ["aaa111", "bbb222"]
    assert all(submit and cv.endswith(".txt") for _, submit, cv in fake_runner.applied)
    assert fake_runner.closed

    applications = await client.get("/applications", headers=bearer(token))
    titles = {a["job"]["title"]: a for a in applications.json()["items"]}
    assert set(titles) == {"PHP Developer", "MERN Stack Developer"}
    assert titles["PHP Developer"]["cv_document_id"] == cv_id
    assert titles["PHP Developer"]["platform"] == "indeed"

    settings = await client.get("/automation/settings", headers=bearer(token))
    assert settings.json()["applied_today"] == 2

    # A second run skips everything already applied to.
    again = await client.post("/automation/runs", json={}, headers=bearer(token))
    second = await _wait_for_run(client, token, again.json()["id"])
    assert second["stats"]["applied"] == 0
    assert {i["external_id"] for i in second["items"]} == {"ccc333", "ddd444"}


async def test_approve_first_waits_then_applies_only_approved(
    client: httpx.AsyncClient, user_account: Account, fake_runner: FakeRunner
) -> None:
    token = await login(client, user_account)
    rule = await client.post(
        "/automation/rules", json={**RULE, "apply_mode": "approve_first"}, headers=bearer(token)
    )
    assert rule.status_code == 201
    started = await client.post("/automation/runs", json={}, headers=bearer(token))
    run = await _wait_for_run(client, token, started.json()["id"])
    assert run["status"] == "awaiting_approval"
    pending = [i for i in run["items"] if i["decision"] == "pending"]
    assert {i["external_id"] for i in pending} == {"aaa111", "bbb222"}
    assert fake_runner.applied == []

    decided = await client.post(
        f"/automation/runs/{run['id']}/decisions",
        json={"approve": [pending[0]["id"]], "reject": [pending[1]["id"]]},
        headers=bearer(token),
    )
    assert decided.status_code == 200, decided.text
    final = await _wait_for_run(client, token, run["id"])
    assert final["status"] == "completed"
    by_id = {i["id"]: i["decision"] for i in final["items"]}
    assert by_id[pending[0]["id"]] == "applied" and by_id[pending[1]["id"]] == "rejected"
    assert [a[0] for a in fake_runner.applied] == [pending[0]["external_id"]]


async def test_needs_input_is_reported_not_submitted(
    client: httpx.AsyncClient, user_account: Account, fake_runner: FakeRunner
) -> None:
    fake_runner.outcome = "needs_input"
    token = await login(client, user_account)
    await client.post("/automation/rules", json=RULE, headers=bearer(token))
    started = await client.post("/automation/runs", json={}, headers=bearer(token))
    run = await _wait_for_run(client, token, started.json()["id"])
    assert run["status"] == "completed"
    needs = [i for i in run["items"] if i["decision"] == "needs_input"]
    assert len(needs) == 2 and needs[0]["questions"] == ["What is your CNIC?"]
    assert (await client.get("/applications", headers=bearer(token))).json()["total"] == 0


async def test_board_block_stops_run_with_clear_message(
    client: httpx.AsyncClient, user_account: Account, fake_runner: FakeRunner
) -> None:
    async def blocked(*_: object, **__: object) -> list[JobCard]:
        raise BoardAccessError("Indeed is showing a verification check (Cloudflare).")

    fake_runner.search = blocked  # type: ignore[method-assign]
    token = await login(client, user_account)
    await client.post("/automation/rules", json=RULE, headers=bearer(token))
    started = await client.post("/automation/runs", json={}, headers=bearer(token))
    run = await _wait_for_run(client, token, started.json()["id"])
    assert run["status"] == "failed"
    assert run["error"].startswith("Indeed is showing a verification check")
    assert fake_runner.closed


async def test_only_one_active_run_and_cancel(
    client: httpx.AsyncClient, user_account: Account, fake_runner: FakeRunner
) -> None:
    token = await login(client, user_account)
    await client.post(
        "/automation/rules", json={**RULE, "apply_mode": "approve_first"}, headers=bearer(token)
    )
    first = await client.post("/automation/runs", json={}, headers=bearer(token))
    await _wait_for_run(client, token, first.json()["id"])  # awaiting approval, not active
    cancelled = await client.post(
        f"/automation/runs/{first.json()['id']}/cancel", headers=bearer(token)
    )
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"

    no_rules_user = await client.post(
        "/automation/runs", json={"rule_ids": ["000000000000000000000000"]}, headers=bearer(token)
    )
    assert no_rules_user.status_code == 422
