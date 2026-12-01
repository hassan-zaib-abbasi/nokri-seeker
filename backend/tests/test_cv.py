import json

import httpx
import pytest
from bson import ObjectId
from fastapi import FastAPI

from app.core.db import MongoConnection
from app.modules.ai.config_service import AIConfigService
from app.modules.ai.models import RouteSettings
from app.modules.candidate.profile_schema import Experience, ProfileContent, Project, Skill
from app.modules.candidate.service import CandidateService
from app.modules.cv.guard import check_cv
from app.modules.cv.schemas import TailoredCVOutput
from tests.conftest import Account, bearer, login
from tests.fakes import FAKE_MODEL, FAKE_PROVIDER, FakeProvider

PROFILE = ProfileContent(
    full_name="Ayesha Siddiqui",
    headline="Backend engineer",
    email="ayesha@example.com",
    phone="+92 300 1234567",
    summary="Backend engineer with 6 years of Python.",
    skills=[
        Skill(name="Python", category="language"),
        Skill(name="FastAPI", category="framework"),
        Skill(name="PostgreSQL", category="database"),
    ],
    experience=[
        Experience(
            title="Senior Backend Engineer",
            company="PayFast",
            start="2022",
            current=True,
            achievements=[
                "Cut payments API p95 latency by 40% with FastAPI",
                "Mentored 4 engineers",
            ],
        ),
        Experience(
            title="Software Engineer",
            company="Daraz",
            start="2019",
            end="2022",
            achievements=["Built order routing for 2M orders/day"],
        ),
    ],
    projects=[
        Project(name="Open ledger", description="Bookkeeping library", technologies=["Python"])
    ],
)
JOB_TEXT = "Senior Python engineer. Must have Python, FastAPI and Kubernetes. PostgreSQL is a plus."


def _tailored(**overrides: object) -> dict:  # type: ignore[type-arg]
    data = {
        "headline": "Senior Python Backend Engineer",
        "summary": "Python backend engineer with 6 years building FastAPI services.",
        "summary_sources": ["summary"],
        "experience": [
            {
                "experience_id": "exp-1",
                "bullets": [
                    {
                        "text": "Reduced p95 latency of the payments API by 70% using FastAPI",
                        "sources": ["exp-1"],
                    },
                    {"text": "Mentored 4 engineers", "sources": ["exp-1"]},
                ],
            },
            {
                "experience_id": "exp-2",
                "bullets": [
                    {"text": "Built order routing handling 2M orders a day", "sources": ["exp-2"]},
                ],
            },
        ],
        "skills": ["FastAPI", "Python", "Rust"],
        "project_ids": ["proj-1"],
        "keywords_used": ["Python", "FastAPI"],
        "notes": ["Led with FastAPI work"],
    }
    data.update(overrides)
    return data


@pytest.fixture
async def cv_user(app: FastAPI, user_account: Account) -> Account:
    container = app.state.container
    config: AIConfigService = container.resolve(AIConfigService)
    for feature in ("cv_tailor", "cover_letter", "fact_check", "ats_suggestions"):
        await config.update_route(
            feature,
            RouteSettings(provider=FAKE_PROVIDER, model=FAKE_MODEL, max_tokens=500, effort="low"),
        )
    await container.resolve(CandidateService).save(user_account.id, PROFILE, None)
    return user_account


def _saved_profile() -> ProfileContent:
    experience = [
        e.model_copy(update={"id": f"exp-{i + 1}"}) for i, e in enumerate(PROFILE.experience)
    ]
    projects = [
        p.model_copy(update={"id": f"proj-{i + 1}"}) for i, p in enumerate(PROFILE.projects)
    ]
    return PROFILE.model_copy(update={"experience": experience, "projects": projects})


def test_guard_flags_invented_numbers_skills_and_roles() -> None:
    tailored = TailoredCVOutput.model_validate(
        _tailored(
            experience=[*_tailored()["experience"], {"experience_id": "exp-9", "bullets": []}]
        )
    )
    codes = [(i.code, i.where) for i in check_cv(_saved_profile(), tailored)]
    assert ("unsupported_number", "exp-1") in codes
    assert ("unknown_skill", "skills") in codes
    assert ("unknown_role", "exp-9") in codes
    assert not any(c == "unsupported_number" and w == "exp-2" for c, w in codes), (
        "2M is in the source"
    )


async def test_ats_report_is_deterministic(client: httpx.AsyncClient, cv_user: Account) -> None:
    token = await login(client, cv_user)
    response = await client.post("/cv/ats", json={"job_text": JOB_TEXT}, headers=bearer(token))
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["source"] == "profile" and 0 <= report["score"] <= 100
    assert {"Python", "FastAPI"} <= set(report["matched_keywords"])
    assert "Kubernetes" in report["missing_keywords"]
    assert {c["key"] for c in report["checks"]} >= {"keywords", "contact", "sections", "length"}
    assert FakeProvider.requests == [] or all(
        "ats" not in r.system[0].text for r in FakeProvider.requests
    )


async def test_tailor_guards_and_saves_into_documents(
    client: httpx.AsyncClient, cv_user: Account
) -> None:
    token = await login(client, cv_user)
    app_ = (
        await client.post(
            "/applications",
            json={"job": {"title": "Python Engineer", "company": "Acme"}},
            headers=bearer(token),
        )
    ).json()
    FakeProvider.script(
        json.dumps(_tailored()),
        json.dumps(
            {
                "unsupported": [
                    {
                        "text": "Reduced p95 latency of the payments API by 70% using FastAPI",
                        "reason": "Profile says 40%",
                    }
                ]
            }
        ),
    )
    response = await client.post(
        "/cv/tailor",
        json={"application_id": app_["id"], "job_text": JOB_TEXT},
        headers=bearer(token),
    )
    assert response.status_code == 201, response.text
    draft = response.json()
    codes = {i["code"] for i in draft["issues"]}
    assert {"unsupported_number", "unknown_skill", "fact_check"} <= codes
    assert draft["fact_checked"] is True
    skills = [s for g in draft["content"]["skills"] for s in g["items"]]
    assert "Rust" not in skills and skills[0] == "FastAPI"
    assert draft["content"]["person"]["headline"] == "Senior Python Backend Engineer"
    assert draft["base"]["experience"][0]["bullets"][0].startswith("Cut payments")
    assert draft["job"]["company"] == "Acme"

    content = draft["content"]
    content["experience"][0]["bullets"][0] = "Cut payments API p95 latency by 40% with FastAPI"
    content["experience"][0]["bullets"][1] = "Mentored 9 engineers"
    edited = (
        await client.patch(
            f"/cv/drafts/{draft['id']}", json={"content": content}, headers=bearer(token)
        )
    ).json()
    texts = [i.get("text") for i in edited["issues"]]
    assert "Reduced p95 latency of the payments API by 70% using FastAPI" not in texts, (
        "fixed claims drop out"
    )
    assert any(
        i["code"] == "unsupported_number" and i["text"] == "Mentored 9 engineers"
        for i in edited["issues"]
    )

    saved = await client.post(
        f"/cv/drafts/{draft['id']}/save", json={"format": "pdf"}, headers=bearer(token)
    )
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["draft"]["status"] == "saved" and body["document"]["kind"] == "cv"
    assert body["document"]["name"] == "CV - Python Engineer - Acme"
    application = (await client.get(f"/applications/{app_['id']}", headers=bearer(token))).json()
    assert application["cv_document_id"] == body["document"]["id"]
    assert application["timeline"][-1]["kind"] == "cv_attached"


async def test_cover_letter_draft_and_docx_save(
    client: httpx.AsyncClient, cv_user: Account, app: FastAPI
) -> None:
    token = await login(client, cv_user)
    FakeProvider.script(
        json.dumps(
            {
                "greeting": "Dear Hiring Manager,",
                "paragraphs": [
                    {"text": "I would like to apply for the Python role.", "sources": []},
                    {"text": "At PayFast I cut API latency by 40%.", "sources": ["exp-1"]},
                    {"text": "I led a team of 12.", "sources": ["exp-1"]},
                ],
                "closing": "Kind regards,",
            }
        ),
        json.dumps({"unsupported": []}),
    )
    response = await client.post(
        "/cv/cover-letter", json={"job_text": JOB_TEXT}, headers=bearer(token)
    )
    assert response.status_code == 201, response.text
    draft = response.json()
    assert draft["kind"] == "cover_letter" and len(draft["content"]["paragraphs"]) == 3
    flagged = [i for i in draft["issues"] if i["code"] == "unsupported_number"]
    assert len(flagged) == 1 and flagged[0]["text"] == "I led a team of 12."
    assert "professional" in FakeProvider.requests[0].system[0].text

    saved = await client.post(
        f"/cv/drafts/{draft['id']}/save", json={"format": "docx"}, headers=bearer(token)
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["document"]["extension"] == "docx"
    listed = (await client.get("/cv/drafts?kind=cover_letter", headers=bearer(token))).json()
    assert [d["id"] for d in listed] == [draft["id"]]


async def test_build_and_preview_from_profile(client: httpx.AsyncClient, cv_user: Account) -> None:
    token = await login(client, cv_user)
    templates = (await client.get("/cv/templates", headers=bearer(token))).json()
    assert {"cv", "cover_letter"} <= {t["kind"] for t in templates}
    preview = await client.post(
        "/cv/preview", json={"template_key": "cv_modern"}, headers=bearer(token)
    )
    assert preview.status_code == 200 and preview.content.startswith(b"%PDF")
    built = await client.post("/cv/build", json={"format": "docx"}, headers=bearer(token))
    assert built.status_code == 201, built.text
    assert built.json()["kind"] == "cv" and built.json()["source"] == "generated"


async def test_generation_requires_profile_and_job(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    response = await client.post("/cv/tailor", json={"job_text": JOB_TEXT}, headers=bearer(token))
    assert response.status_code == 422 and response.json()["error"]["code"] == "no_profile"


async def test_refine_starts_a_new_round_from_the_edited_draft(
    client: httpx.AsyncClient, cv_user: Account
) -> None:
    token = await login(client, cv_user)
    FakeProvider.script(json.dumps(_tailored()), json.dumps({"unsupported": []}))
    first = (
        await client.post("/cv/tailor", json={"job_text": JOB_TEXT}, headers=bearer(token))
    ).json()
    content = first["content"]
    content["summary"] = "My own edited summary."
    await client.patch(
        f"/cv/drafts/{first['id']}", json={"content": content}, headers=bearer(token)
    )

    FakeProvider.script(
        json.dumps(_tailored(summary="Python engineer focused on FastAPI APIs.")),
        json.dumps({"unsupported": []}),
    )
    response = await client.post(
        f"/cv/drafts/{first['id']}/refine",
        json={"feedback": "Shorter summary, lead with FastAPI"},
        headers=bearer(token),
    )
    assert response.status_code == 201, response.text
    second = response.json()
    assert second["id"] != first["id"]
    assert second["round"] == 2 and second["parent_id"] == first["id"]
    assert second["feedback"] == ["Shorter summary, lead with FastAPI"]
    assert second["content"]["summary"] == "Python engineer focused on FastAPI APIs."
    prompt = FakeProvider.requests[0].messages
    assert "My own edited summary." in str(prompt) and "lead with FastAPI" in str(prompt)
    assert JOB_TEXT in str(prompt), "the job is re-used from the first round"

    FakeProvider.script(json.dumps(_tailored()), json.dumps({"unsupported": []}))
    third = (
        await client.post(
            f"/cv/drafts/{second['id']}/refine",
            json={"feedback": "Add Kubernetes"},
            headers=bearer(token),
        )
    ).json()
    assert third["round"] == 3
    assert third["feedback"] == ["Shorter summary, lead with FastAPI", "Add Kubernetes"]
    original = (await client.get(f"/cv/drafts/{first['id']}", headers=bearer(token))).json()
    assert original["content"]["summary"] == "My own edited summary.", "earlier rounds stay"


async def test_refine_works_for_older_drafts_without_a_stored_job(
    client: httpx.AsyncClient, cv_user: Account, app: FastAPI
) -> None:
    token = await login(client, cv_user)
    FakeProvider.script(json.dumps(_tailored()), json.dumps({"unsupported": []}))
    first = (
        await client.post("/cv/tailor", json={"job_text": JOB_TEXT}, headers=bearer(token))
    ).json()
    drafts = app.state.container.resolve(MongoConnection).db["cv_drafts"]
    await drafts.update_one(
        {"_id": ObjectId(first["id"])}, {"$unset": {"target": "", "round": "", "feedback": ""}}
    )

    FakeProvider.script(json.dumps(_tailored()), json.dumps({"unsupported": []}))
    response = await client.post(
        f"/cv/drafts/{first['id']}/refine", json={"feedback": "Shorter"}, headers=bearer(token)
    )
    assert response.status_code == 201, response.text
    assert response.json()["round"] == 2
    prompt = str(FakeProvider.requests[0].messages)
    assert "previous draft is already tailored" in prompt and "FastAPI" in prompt


async def test_trusted_feedback_counts_as_a_source(
    client: httpx.AsyncClient, cv_user: Account
) -> None:
    token = await login(client, cv_user)
    FakeProvider.script(json.dumps(_tailored()), json.dumps({"unsupported": []}))
    first = (
        await client.post("/cv/tailor", json={"job_text": JOB_TEXT}, headers=bearer(token))
    ).json()
    summary = "Python engineer who also spent 2 years at Intercom working remotely."
    fact = "I worked at Intercom for 2 years as a remote Associate Engineer"

    FakeProvider.script(
        json.dumps(_tailored(summary=summary, summary_sources=["summary"])),
        json.dumps({"unsupported": []}),
    )
    plain = (
        await client.post(
            f"/cv/drafts/{first['id']}/refine", json={"feedback": fact}, headers=bearer(token)
        )
    ).json()
    assert any(
        i["code"] == "unsupported_number" and i["where"] == "summary" for i in plain["issues"]
    ), "untrusted guidance is not a source"
    assert plain["trusted_facts"] == []

    FakeProvider.script(
        json.dumps(_tailored(summary=summary, summary_sources=["summary", "note-1"])),
        json.dumps({"unsupported": []}),
    )
    response = await client.post(
        f"/cv/drafts/{first['id']}/refine",
        json={"feedback": fact, "trust_feedback": True},
        headers=bearer(token),
    )
    assert response.status_code == 201, response.text
    trusted = response.json()
    assert trusted["trusted_facts"] == [fact]
    assert not any(i["where"] == "summary" for i in trusted["issues"])
    tailor_prompt, check_prompt = (str(r.messages) for r in FakeProvider.requests)
    assert "note-1: " + fact in tailor_prompt
    assert fact in check_prompt, "the fact check sees the confirmed notes"

    FakeProvider.script(json.dumps(_tailored()), json.dumps({"unsupported": []}))
    later = (
        await client.post(
            f"/cv/drafts/{trusted['id']}/refine",
            json={"feedback": "Shorter"},
            headers=bearer(token),
        )
    ).json()
    assert later["trusted_facts"] == [fact], "confirmed facts carry into later rounds"
