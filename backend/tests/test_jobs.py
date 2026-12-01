import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.core.db import MongoConnection
from app.modules.jobs.models import JobPostingData, JobQuery, WorkMode
from app.modules.jobs.service import JobsService
from app.modules.jobs.sources.aggregators import JSearchSource
from app.modules.jobs.sources.base import SourceContext
from app.modules.jobs.sources.json_api import RozeeSource
from app.modules.jobs.sources.remote_boards import ArbeitnowSource, RemoteOkSource, RemotiveSource
from app.modules.jobs.sources_service import SourcesService
from app.modules.jobs.text import canonical_url, html_to_text
from tests.conftest import Account, bearer, login

NOW = datetime.now(timezone.utc)
RECENT = (NOW - timedelta(days=2)).isoformat()
OLD = (NOW - timedelta(days=40)).isoformat()

REMOTIVE = {
    "jobs": [
        {
            "id": 1,
            "url": "https://remotive.com/remote-jobs/1?utm_source=x",
            "title": "Senior Python Engineer",
            "company_name": "Acme Inc.",
            "candidate_required_location": "Worldwide",
            "job_type": "full_time",
            "publication_date": RECENT,
            "tags": ["python", "fastapi"],
            "description": "<p>Build <b>APIs</b> with Postgres</p>",
        },
        {
            "id": 2,
            "url": "https://remotive.com/remote-jobs/2",
            "title": "Old Role",
            "company_name": "Old Co",
            "publication_date": OLD,
            "tags": [],
            "description": "old",
        },
    ]
}
REMOTEOK = [
    {"legal": "API Terms of Service"},
    {
        "id": "9",
        "position": "Senior Python Engineer ",
        "company": "ACME",
        "tags": ["python"],
        "location": "Worldwide",
        "url": "https://remoteok.com/remote-jobs/9",
        "date": RECENT,
        "salary_min": 90000,
        "salary_max": 120000,
        "description": "Python and Django",
    },
    {
        "id": "10",
        "position": "Designer",
        "company": "Pixels",
        "tags": ["figma"],
        "url": "https://remoteok.com/10",
        "date": RECENT,
        "description": "Figma",
    },
]
ARBEITNOW = {
    "data": [
        {
            "slug": "x-1",
            "company_name": "Berlin GmbH",
            "title": "Python Developer",
            "description": "Python, Kafka",
            "remote": False,
            "url": "https://arbeitnow.com/x-1",
            "tags": ["python"],
            "job_types": ["full time"],
            "location": "Berlin",
            "created_at": int(NOW.timestamp()),
        },
    ]
}
JSEARCH = {
    "data": [
        {
            "job_id": "abc",
            "employer_name": "Systems Ltd",
            "job_title": "Python Developer",
            "job_description": "Django REST",
            "job_apply_link": "https://careers.systemsltd.com/1",
            "job_city": "Lahore",
            "job_country": "PK",
            "job_is_remote": False,
            "job_posted_at_datetime_utc": RECENT,
            "job_min_salary": 300000,
            "job_max_salary": 450000,
            "job_salary_currency": "PKR",
            "job_salary_period": "MONTH",
            "job_employment_type": "FULLTIME",
            "job_publisher": "Rozee.pk",
        },
    ]
}
ROZEE = {
    "result": {
        "jobs": [
            {
                "jid": 77,
                "title": "Backend Engineer",
                "company": {"name": "Arbisoft"},
                "city": "Lahore",
                "permalink": "https://www.rozee.pk/job/77",
                "desc": "Python",
                "min": 250000,
            }
        ]
    }
}


def mock_http(routes: dict[str, Callable[[httpx.Request], Any]]) -> Callable[[], httpx.AsyncClient]:
    def handler(request: httpx.Request) -> httpx.Response:
        for prefix, respond in routes.items():
            if str(request.url).startswith(prefix):
                return httpx.Response(200, json=respond(request))
        return httpx.Response(404, json={"error": "no route"})

    return lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler))


def ctx(config: dict[str, Any], routes: dict[str, Callable[[httpx.Request], Any]]) -> SourceContext:
    return SourceContext(config, mock_http(routes)(), 50, 5000)


def test_text_helpers() -> None:
    assert (
        canonical_url("https://Remotive.com/jobs/1/?utm_source=x&id=3&gh_src=y")
        == "https://remotive.com/jobs/1?id=3"
    )
    assert (
        html_to_text("<p>Build <b>APIs</b></p><ul><li>Python</li></ul>") == "Build APIs\n\n• Python"
    )


async def test_remote_board_adapters_normalize() -> None:
    remotive = await RemotiveSource().search(
        JobQuery(keywords="python"),
        ctx(
            {"base_url": "https://remotive.test/api"}, {"https://remotive.test": lambda r: REMOTIVE}
        ),
    )
    assert (
        remotive[0].work_mode is WorkMode.REMOTE
        and remotive[0].description == "Build APIs with Postgres"
    )
    assert remotive[0].posted_at is not None

    remoteok = await RemoteOkSource().search(
        JobQuery(keywords="python"),
        ctx({"base_url": "https://rok.test"}, {"https://rok.test": lambda r: REMOTEOK}),
    )
    assert [j.title for j in remoteok] == [
        "Senior Python Engineer"
    ], "legal row and non-matching jobs dropped"
    assert remoteok[0].salary_min == 90000 and remoteok[0].salary_currency == "USD"

    arbeit = await ArbeitnowSource().search(
        JobQuery(keywords="python"),
        ctx({"base_url": "https://an.test", "pages": 1}, {"https://an.test": lambda r: ARBEITNOW}),
    )
    assert arbeit[0].work_mode is WorkMode.ONSITE and arbeit[0].location == "Berlin"


async def test_jsearch_sends_key_and_maps_salary() -> None:
    seen: dict[str, Any] = {}

    def respond(request: httpx.Request) -> Any:
        seen["headers"] = dict(request.headers)
        seen["params"] = dict(request.url.params)
        return JSEARCH

    jobs = await JSearchSource().search(
        JobQuery(keywords="python developer", location="Lahore", days=3),
        ctx(
            {"base_url": "https://js.test/search", "rapidapi_host": "js.test", "api_key": "k-123"},
            {"https://js.test": respond},
        ),
    )
    assert seen["headers"]["x-rapidapi-key"] == "k-123"
    assert (
        seen["params"]["query"] == "python developer in Lahore"
        and seen["params"]["date_posted"] == "3days"
    )
    assert (jobs[0].salary_currency, jobs[0].salary_period, jobs[0].location) == (
        "PKR",
        "month",
        "Lahore, PK",
    )


async def test_rozee_partner_mapping_comes_from_config() -> None:
    config = {
        "base_url": "https://rozee.test/api/jobs",
        "api_key": "secret",
        "auth_header": "Authorization",
        "auth_prefix": "Bearer ",
        "keywords_param": "q",
        "items_path": "result.jobs",
        "map_title": "title",
        "map_company": "company.name",
        "map_url": "permalink",
        "map_id": "jid",
        "map_location": "city",
        "map_description": "desc",
        "map_salary_min": "min",
        "salary_currency": "PKR",
    }
    seen: dict[str, Any] = {}

    def respond(request: httpx.Request) -> Any:
        seen["auth"] = request.headers.get("authorization")
        return ROZEE

    jobs = await RozeeSource().search(
        JobQuery(keywords="python"), ctx(config, {"https://rozee.test": respond})
    )
    assert seen["auth"] == "Bearer secret"
    assert (jobs[0].company, jobs[0].external_id, jobs[0].salary_currency) == (
        "Arbisoft",
        "77",
        "PKR",
    )
    assert RozeeSource.missing_fields({}) == [
        "base_url",
        "api_key",
        "map_title",
        "map_company",
        "map_url",
    ]


@pytest.fixture
def jobs_service(app: FastAPI) -> JobsService:
    service: JobsService = app.state.container.resolve(JobsService)
    factory = mock_http(
        {
            "https://remotive.com": lambda r: REMOTIVE,
            "https://remoteok.com": lambda r: REMOTEOK,
            "https://www.arbeitnow.com": lambda r: ARBEITNOW,
        }
    )
    service._http_factory = factory
    app.state.container.resolve(SourcesService)._http_factory = factory
    return service


async def test_fetch_dedups_across_sources_and_filters_by_date(
    client: httpx.AsyncClient, app: FastAPI, jobs_service: JobsService, user_account: Account
) -> None:
    token = await login(client, user_account)
    result = await client.post(
        "/jobs/fetch", json={"keywords": "python", "days": 14}, headers=bearer(token)
    )
    assert result.status_code == 200, result.text
    body = result.json()
    reports = {r["source"]: r for r in body["reports"]}
    assert set(reports) == {
        "remotive",
        "remoteok",
        "arbeitnow",
    }, "unconfigured keyed sources are skipped"
    jobs = (
        await client.get("/jobs", params={"keywords": "python", "days": 14}, headers=bearer(token))
    ).json()
    titles = sorted(j["title"].strip() for j in jobs)
    assert titles == [
        "Python Developer",
        "Senior Python Engineer",
    ], "Acme on Remotive + ACME on RemoteOK merged"
    acme = next(j for j in jobs if j["company"].lower().startswith("acme"))
    assert {s["source"] for s in acme["sources"]} == {"remotive", "remoteok"}
    assert {"Python", "PostgreSQL"} <= set(acme["skills"])
    assert all(j["title"] != "Old Role" for j in jobs)

    again = (
        await client.post(
            "/jobs/fetch", json={"keywords": "python", "days": 14}, headers=bearer(token)
        )
    ).json()
    assert all(r["cached"] for r in again["reports"]), "second identical fetch is served from cache"
    db = app.state.container.resolve(MongoConnection).db
    assert await db["job_postings"].count_documents({}) == 3


async def test_states_hide_and_save(
    client: httpx.AsyncClient, jobs_service: JobsService, user_account: Account
) -> None:
    token = await login(client, user_account)
    await client.post("/jobs/fetch", json={"keywords": "python"}, headers=bearer(token))
    jobs = (await client.get("/jobs", params={"keywords": "python"}, headers=bearer(token))).json()
    first, second = jobs[0]["id"], jobs[1]["id"]
    await client.put(f"/jobs/{first}/state", json={"saved": True}, headers=bearer(token))
    await client.put(f"/jobs/{second}/state", json={"hidden": True}, headers=bearer(token))
    visible = (
        await client.get("/jobs", params={"keywords": "python"}, headers=bearer(token))
    ).json()
    assert [j["id"] for j in visible] == [first]
    saved = (await client.get("/jobs", params={"saved": True}, headers=bearer(token))).json()
    assert [j["id"] for j in saved] == [first]


async def test_file_import_is_private(
    client: httpx.AsyncClient, user_account: Account, admin_account: Account
) -> None:
    token = await login(client, user_account)
    rows = [
        {
            "title": "Data Engineer",
            "company": "Careem",
            "url": "https://careem.com/jobs/1",
            "location": "Karachi",
            "description": "Spark and SQL",
            "posted_at": RECENT,
        },
        {"title": "", "company": "x", "url": ""},
    ]
    result = await client.post(
        "/jobs/import/file",
        files={"file": ("jobs.json", json.dumps(rows).encode())},
        headers=bearer(token),
    )
    assert result.status_code == 201
    assert result.json()["imported"] == 1 and result.json()["errors"][0]["row"] == 2
    job_id = result.json()["job_ids"][0]
    mine = (await client.get(f"/jobs/{job_id}", headers=bearer(token))).json()
    assert mine["private"] is True and "SQL" in mine["skills"]
    other = await login(client, admin_account)
    assert (await client.get(f"/jobs/{job_id}", headers=bearer(other))).status_code == 404


async def test_connections_store_user_keys_encrypted(
    client: httpx.AsyncClient, app: FastAPI, user_account: Account
) -> None:
    token = await login(client, user_account)
    before = {
        c["descriptor"]["key"]: c
        for c in (await client.get("/connections", headers=bearer(token))).json()
    }
    assert before["jsearch"]["configured"] is False and "api_key" in before["jsearch"]["missing"]
    updated = await client.put(
        "/connections/jsearch",
        json={"values": {"api_key": "my-rapidapi-key-1234"}},
        headers=bearer(token),
    )
    assert updated.status_code == 200
    view = updated.json()
    assert view["configured"] is True and view["uses_own_key"] is True
    assert view["values"][0]["value"] == "••••1234"
    raw = (
        await app.state.container.resolve(MongoConnection)
        .db["user_source_settings"]
        .find_one({"source_key": "jsearch"})
    )
    assert raw is not None and "my-rapidapi-key" not in json.dumps(raw, default=str)
    bad = await client.put(
        "/connections/jsearch", json={"values": {"base_url": "https://evil"}}, headers=bearer(token)
    )
    assert bad.status_code == 422, "users may only set fields marked user-overridable"


async def test_store_merges_fuzzy_duplicates(app: FastAPI) -> None:
    service: JobsService = app.state.container.resolve(JobsService)
    base = dict(company="Acme Inc", location="Remote", description="x", source="remotive")
    first = await service.store(
        JobPostingData(title="Senior Backend Engineer (Python)", url="https://a.test/1", **base)
    )
    second = await service.store(
        JobPostingData(
            title="Senior Backend Engineer - Python",
            url="https://b.test/2",
            **{**base, "source": "remoteok"},
        )
    )
    different = await service.store(
        JobPostingData(title="Frontend Engineer", url="https://c.test/3", **base)
    )
    assert first == second and different != first
