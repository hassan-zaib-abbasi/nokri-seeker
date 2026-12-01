import json
from datetime import datetime, timezone

import httpx
import pytest
from fastapi import FastAPI

from app.modules.ai.config_service import AIConfigService
from app.modules.ai.models import RouteSettings
from app.modules.candidate.profile_schema import Preferences, ProfileContent, Skill
from app.modules.candidate.public import CandidateContext
from app.modules.candidate.service import CandidateService
from app.modules.jobs.public import JobView, WorkMode
from app.modules.jobs.service import JobsService
from app.modules.jobs.sources_service import SourcesService
from app.modules.matching.analysis_schema import JobAnalysis, RequiredSkill, Verdict
from app.modules.matching.scoring import (
    ComponentScore,
    ExperienceComponent,
    MatchContext,
    PreferencesComponent,
    RoleComponent,
    SkillsComponent,
    WeightedStrategy,
)
from tests.conftest import Account, bearer, login
from tests.fakes import FAKE_MODEL, FAKE_PROVIDER, FakeProvider
from tests.test_jobs import ARBEITNOW, REMOTEOK, REMOTIVE, mock_http

NOW = datetime.now(timezone.utc)
SETTINGS = {
    "matching.must_have_weight": 2.0,
    "matching.skills_prior": {"weight": 0.0, "value": 0.3},
    "matching.title_stopwords": ["senior", "engineer", "developer"],
}


def job(**overrides: object) -> JobView:
    base = dict(
        id="j1",
        title="Senior Python Engineer",
        company="Acme",
        location="Remote",
        work_mode=WorkMode.REMOTE,
        employment_type=None,
        description="We need 5+ years of Python. Django a plus.",
        url="https://x",
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        salary_period=None,
        posted_at=NOW,
        first_seen_at=NOW,
        skills=["Python", "Django", "Kafka"],
        tags=[],
        sources=[],
        private=False,
    )
    return JobView.model_validate({**base, **overrides})


def context(**profile: object) -> MatchContext:
    content = ProfileContent(
        full_name="A",
        seniority="mid",
        total_experience_years=3,
        skills=[
            Skill(name="Python", category="language"),
            Skill(name="Django", category="framework"),
        ],
        **profile,  # type: ignore[arg-type]
    )
    prefs = Preferences(
        work_modes=["remote"],
        salary_min_usd=4000,
        target_roles=["Backend Engineer"],
        deal_breakers=["crypto"],
    )
    candidate = CandidateContext("u", content, 1, prefs, 1, "{}", "python")
    return MatchContext(
        candidate=candidate,
        semantic={},
        analyses={},
        settings=SETTINGS,
        usd_to_pkr=280,
        candidate_skills={"python", "django"},
    )


def test_skills_component_explains_matched_and_missing() -> None:
    score = SkillsComponent().score(job(), context())
    assert score.value == pytest.approx(2 / 3)
    assert score.details["matched"] == ["Python", "Django"] and score.details["missing"] == [
        "Kafka"
    ]

    ctx = context()
    ctx.analyses["j1"] = JobAnalysis(
        summary="",
        must_have=[RequiredSkill(name="Python"), RequiredSkill(name="Kafka")],
        nice_to_have=[RequiredSkill(name="Django")],
        responsibilities=[],
        red_flags=[],
        verdict=Verdict.CONSIDER,
        verdict_reasons=[],
        talking_points=[],
        min_years=5,
    )
    weighted = SkillsComponent().score(job(), ctx)
    assert weighted.value == pytest.approx((2 + 1) / (4 + 1)), "must-haves count double"


def test_experience_gap_is_explained() -> None:
    score = ExperienceComponent().score(job(), context())
    assert score.details["required_years"] == 5 and score.details["candidate_years"] == 3
    assert (
        score.details["job_seniority"] == "senior" and score.details["candidate_seniority"] == "mid"
    )
    assert 0 < (score.value or 0) < 1


def test_preferences_salary_conversion_and_deal_breakers() -> None:
    pkr_job = job(
        salary_min=900000, salary_max=1_400_000, salary_currency="PKR", salary_period="month"
    )
    score = PreferencesComponent().score(pkr_job, context())
    assert score.details["offered_usd_month"] == 5000 and score.details["salary_ok"] is True
    crypto = PreferencesComponent().score(job(description="Join our crypto exchange"), context())
    assert crypto.details["deal_breakers"] == ["crypto"]


def test_weighted_strategy_redistributes_missing_components() -> None:
    combined = WeightedStrategy().combine(
        [
            ComponentScore(key="skills", value=1.0),
            ComponentScore(key="semantic", value=None),
            ComponentScore(key="experience", value=0.5),
        ],
        {"skills": 0.4, "semantic": 0.4, "experience": 0.2},
    )
    assert combined == pytest.approx((0.4 * 1 + 0.2 * 0.5) / 0.6)


@pytest.fixture
async def profile_user(app: FastAPI, user_account: Account) -> Account:
    candidate: CandidateService = app.state.container.resolve(CandidateService)
    await candidate.save(
        user_account.id,
        ProfileContent(
            full_name="Ayesha",
            headline="Python backend engineer",
            seniority="senior",
            total_experience_years=6,
            skills=[
                Skill(name="Python", category="language", years=6),
                Skill(name="FastAPI", category="framework"),
                Skill(name="PostgreSQL", category="database"),
            ],
        ),
        None,
    )
    await candidate.save_preferences(
        user_account.id, Preferences(work_modes=["remote"], target_roles=["Python Engineer"])
    )
    factory = mock_http(
        {
            "https://remotive.com": lambda r: REMOTIVE,
            "https://remoteok.com": lambda r: REMOTEOK,
            "https://www.arbeitnow.com": lambda r: ARBEITNOW,
        }
    )
    app.state.container.resolve(JobsService)._http_factory = factory
    app.state.container.resolve(SourcesService)._http_factory = factory
    return user_account


async def test_search_scores_and_sorts(client: httpx.AsyncClient, profile_user: Account) -> None:
    token = await login(client, profile_user)
    response = await client.post(
        "/search", json={"keywords": "python", "days": 14}, headers=bearer(token)
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["profile_ready"] is True
    scores = [i["match"]["score"] for i in body["items"]]
    assert scores == sorted(scores, reverse=True) and all(s is not None for s in scores)
    top = body["items"][0]
    assert (
        top["job"]["company"].lower().startswith("acme")
    ), "remote python job ranks above onsite Berlin job"
    keys = {c["key"] for c in top["match"]["components"]}
    assert keys == {"semantic", "skills", "role", "experience", "preferences"}

    filtered = await client.post(
        "/search",
        json={"keywords": "python", "min_score": 101 - 1, "fetch": False},
        headers=bearer(token),
    )
    assert all(i["match"]["score"] >= 100 for i in filtered.json()["items"])


async def test_search_without_profile_returns_jobs_unscored(
    client: httpx.AsyncClient, app: FastAPI, admin_account: Account, profile_user: Account
) -> None:
    token = await login(client, admin_account)
    body = (await client.post("/search", json={"keywords": "python"}, headers=bearer(token))).json()
    assert body["profile_ready"] is False
    assert body["items"] and all(i["match"] is None for i in body["items"])


async def test_ai_analysis_feeds_back_into_match(
    client: httpx.AsyncClient, app: FastAPI, profile_user: Account
) -> None:
    config: AIConfigService = app.state.container.resolve(AIConfigService)
    await config.update_route(
        "job_analysis", RouteSettings(provider=FAKE_PROVIDER, model=FAKE_MODEL, max_tokens=2000)
    )
    token = await login(client, profile_user)
    items = (
        await client.post("/search", json={"keywords": "python"}, headers=bearer(token))
    ).json()["items"]
    job_id = items[0]["job"]["id"]
    before = items[0]["match"]
    FakeProvider.script(
        json.dumps(
            {
                "summary": "Backend role",
                "seniority": "senior",
                "min_years": 8,
                "must_have": [{"name": "Python", "years": 5}, {"name": "Go", "years": 3}],
                "nice_to_have": [],
                "responsibilities": ["Build APIs"],
                "red_flags": ["No salary listed"],
                "verdict": "consider",
                "verdict_reasons": ["Requires Go; profile shows none"],
                "talking_points": ["6 years of Python"],
            }
        )
    )
    analysis = await client.post(f"/matches/{job_id}/analysis", headers=bearer(token))
    assert analysis.status_code == 200, analysis.text
    body = analysis.json()
    assert body["analysis"]["verdict"] == "consider" and body["match"]["analyzed"] is True
    skills = next(c for c in body["match"]["components"] if c["key"] == "skills")
    assert skills["details"]["missing"] == ["Go"]
    assert body["match"]["score"] != before["score"]
    assert (
        "6 years of Python" not in FakeProvider.requests[0].messages[0]["content"]
    ), "profile is in cached system block"
    assert (
        FakeProvider.requests[0].system[-1].cache is True
        or FakeProvider.requests[0].system[1].cache is True
    )

    detail = (await client.get(f"/matches/{job_id}", headers=bearer(token))).json()
    assert detail["analysis"]["red_flags"] == ["No salary listed"]


async def test_admin_settings_validate_shape(
    client: httpx.AsyncClient, admin_account: Account
) -> None:
    token = await login(client, admin_account)
    ok = await client.put(
        "/admin/settings/matching.weights",
        json={
            "value": {
                "semantic": 0.1,
                "skills": 0.5,
                "role": 0.1,
                "experience": 0.2,
                "preferences": 0.1,
            }
        },
        headers=bearer(token),
    )
    assert ok.status_code == 200
    bad = await client.put(
        "/admin/settings/matching.weights", json={"value": {"skills": 1}}, headers=bearer(token)
    )
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "setting_invalid"
    public = (await client.get("/settings/public", headers=bearer(token))).json()
    assert public["fx.usd_to_pkr"] == 280.0


def test_role_component_ignores_generic_title_words() -> None:
    ctx = context(roles=["Backend Engineer", "Python Developer"])
    assert RoleComponent().score(job(title="Senior Python Engineer"), ctx).value == 1.0
    assert RoleComponent().score(job(title="Senior Radar Systems Engineer"), ctx).value == 0.0
    closest = RoleComponent().score(job(title="Backend Engineer - Payments"), ctx)
    assert closest.details["closest_role"] == "Backend Engineer"
