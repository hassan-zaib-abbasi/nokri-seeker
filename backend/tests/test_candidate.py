import json
from datetime import date

import httpx
import pytest
from fastapi import FastAPI

from app.modules.ai.config_service import AIConfigService
from app.modules.ai.models import RouteSettings
from app.modules.candidate.profile_schema import Experience
from app.modules.candidate.service import estimate_experience_years
from tests.conftest import Account, bearer, login
from tests.fakes import FAKE_MODEL, FAKE_PROVIDER, FakeProvider
from tests.test_documents import CV_DOCX

EXTRACTED = {
    "full_name": "Ayesha Siddiqui",
    "headline": "Backend Engineer",
    "email": "ayesha@example.com",
    "summary": "Builds APIs.",
    "seniority": "senior",
    "total_experience_years": None,
    "skills": [
        {"name": "JS", "category": "language", "proficiency": "intermediate", "years": 2},
        {"name": "javascript", "category": "language", "proficiency": "advanced", "years": 4},
        {"name": "Postgres", "category": "other", "proficiency": None, "years": None},
    ],
    "tech_stack": ["k8s", "Kubernetes", "golang"],
    "experience": [
        {
            "title": "Senior Engineer",
            "company": "PayFast",
            "start": "2022-01",
            "end": None,
            "current": True,
        },
        {"title": "Engineer", "company": "Daraz", "start": "2019-01", "end": "2021-12"},
    ],
    "education": [{"degree": "BS CS", "institution": "LUMS"}],
}


@pytest.fixture
async def fake_ai(app: FastAPI) -> None:
    config: AIConfigService = app.state.container.resolve(AIConfigService)
    await config.update_route(
        "cv_parse", RouteSettings(provider=FAKE_PROVIDER, model=FAKE_MODEL, max_tokens=4000)
    )


async def _profile_with_cv(client: httpx.AsyncClient, token: str) -> dict:  # type: ignore[type-arg]
    upload = await client.post(
        "/documents",
        files={"file": ("cv.docx", CV_DOCX)},
        data={"kind": "cv"},
        headers=bearer(token),
    )
    FakeProvider.script(json.dumps(EXTRACTED))
    draft = await client.post("/candidate/profile/extract", json={}, headers=bearer(token))
    assert draft.status_code == 200, draft.text
    return {"draft": draft.json(), "document_id": upload.json()["id"]}


def test_experience_years_merge_overlaps() -> None:
    roles = [
        Experience(title="a", company="x", start="2020-01", end="2020-12"),
        Experience(title="b", company="y", start="2020-06", end="2021-12"),
        Experience(title="c", company="z", start="2023", current=True),
    ]
    assert estimate_experience_years(roles, date(2024, 12, 15)) == 4.0


async def test_extract_normalizes_and_review_saves_versions(
    client: httpx.AsyncClient, fake_ai: None, user_account: Account
) -> None:
    token = await login(client, user_account)
    result = await _profile_with_cv(client, token)
    draft = result["draft"]["content"]

    skills = {s["name"]: s for s in draft["skills"]}
    assert set(skills) == {"JavaScript", "PostgreSQL"}, "aliases merge into canonical names"
    assert skills["JavaScript"]["proficiency"] == "advanced" and skills["JavaScript"]["years"] == 4
    assert skills["PostgreSQL"]["category"] == "database"
    assert draft["tech_stack"] == ["Kubernetes", "Go"]
    assert [e["id"] for e in draft["experience"]] == ["exp-1", "exp-2"]
    assert draft["total_experience_years"] is not None, "estimated from role dates"
    assert "Ayesha" not in FakeProvider.requests[0].system[0].text, "CV text goes in the user turn"

    assert (await client.get("/candidate/profile", headers=bearer(token))).json() is None
    corrected = {**draft, "headline": "Senior Backend Engineer"}
    saved = await client.put(
        "/candidate/profile",
        json={"content": corrected, "source_document_id": result["document_id"]},
        headers=bearer(token),
    )
    assert saved.status_code == 200
    assert saved.json()["version"] == 1 and saved.json()["source"] == "ai_reviewed"
    assert (await client.get("/candidate/profile/draft", headers=bearer(token))).json() is None

    second = await client.put(
        "/candidate/profile",
        json={"content": {**corrected, "summary": "v2"}},
        headers=bearer(token),
    )
    assert second.json()["version"] == 2 and second.json()["source"] == "user"
    restored = await client.post("/candidate/profile/versions/1/restore", headers=bearer(token))
    assert restored.json()["version"] == 3
    assert restored.json()["content"]["summary"] == "Builds APIs."
    versions = (await client.get("/candidate/profile/versions", headers=bearer(token))).json()
    assert [v["version"] for v in versions] == [3, 2, 1]


async def test_preferences_and_completeness(
    client: httpx.AsyncClient, fake_ai: None, user_account: Account
) -> None:
    token = await login(client, user_account)
    empty = (await client.get("/candidate/completeness", headers=bearer(token))).json()
    assert empty["score"] == 0

    result = await _profile_with_cv(client, token)
    await client.put(
        "/candidate/profile", json={"content": result["draft"]["content"]}, headers=bearer(token)
    )
    partial = (await client.get("/candidate/completeness", headers=bearer(token))).json()
    assert 0 < partial["score"] < 100
    assert "target_roles" in partial["missing"]

    prefs = await client.put(
        "/candidate/preferences",
        json={
            "target_roles": ["Backend Engineer"],
            "work_modes": ["remote"],
            "locations": ["Lahore"],
            "salary_min_usd": 3000,
            "notice_period_weeks": 4,
        },
        headers=bearer(token),
    )
    assert prefs.status_code == 200 and prefs.json()["version"] == 1
    after = (await client.get("/candidate/completeness", headers=bearer(token))).json()
    assert after["score"] > partial["score"]
    assert "target_roles" not in after["missing"]
    bad = await client.put(
        "/candidate/preferences", json={"work_modes": ["moon"]}, headers=bearer(token)
    )
    assert bad.status_code == 422


async def test_profiles_are_private(
    client: httpx.AsyncClient, fake_ai: None, user_account: Account, admin_account: Account
) -> None:
    token = await login(client, user_account)
    result = await _profile_with_cv(client, token)
    await client.put(
        "/candidate/profile", json={"content": result["draft"]["content"]}, headers=bearer(token)
    )
    other = await login(client, admin_account)
    assert (await client.get("/candidate/profile", headers=bearer(other))).json() is None
    missing = await client.get("/candidate/profile/versions/1", headers=bearer(other))
    assert missing.status_code == 404
    foreign = await client.post(
        "/candidate/profile/extract",
        json={"document_id": result["document_id"]},
        headers=bearer(other),
    )
    assert foreign.status_code == 404
