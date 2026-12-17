import io

import docx
import httpx
import pytest

from app.core.errors import ValidationAppError
from app.modules.documents.validation import UploadRules, sanitize_filename, validate_upload
from tests.conftest import Account, bearer, login

RULES = UploadRules(frozenset({"pdf", "docx", "txt", "md"}), 1024 * 1024, 150)


def make_docx(*paragraphs: tuple[str, str | None]) -> bytes:
    document = docx.Document()
    for text, style in paragraphs:
        document.add_paragraph(text, style=style)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


CV_DOCX = make_docx(
    ("Ayesha Siddiqui", "Title"),
    ("Experience", "Heading 1"),
    ("Senior Engineer at PayFast, 2022 - present", None),
    ("Skills", "Heading 1"),
    ("Python, FastAPI, MongoDB", None),
)


def test_sanitize_filename_strips_paths_and_unsafe_characters() -> None:
    assert sanitize_filename("../../etc/passwd", 150) == "passwd"
    assert sanitize_filename("C:\\Users\\me\\My CV<script>.pdf", 150) == "My CV_script_.pdf"
    assert sanitize_filename("\x00\x07", 150) == "document"


@pytest.mark.parametrize(
    ("filename", "data", "code"),
    [
        ("cv.exe", b"MZ", "file_type_not_allowed"),
        ("cv.pdf", b"not a pdf", "file_content_mismatch"),
        ("cv.docx", b"%PDF-1.4", "file_content_mismatch"),
        ("cv.pdf", b"", "empty_file"),
        ("cv.pdf", b"%PDF-" + b"0" * (1024 * 1024), "file_too_large"),
        ("noextension", b"%PDF-", "missing_extension"),
    ],
    ids=["exe", "fake-pdf", "pdf-as-docx", "empty", "too-large", "no-extension"],
)
def test_upload_validation_rejects_bad_files(filename: str, data: bytes, code: str) -> None:
    with pytest.raises(ValidationAppError) as caught:
        validate_upload(filename, data, RULES)
    assert caught.value.code == code


async def _upload(
    client: httpx.AsyncClient, token: str, name: str, data: bytes, **form: str
) -> httpx.Response:
    return await client.post(
        "/documents",
        files={"file": (name, data)},
        data={"kind": "cv", **form},
        headers=bearer(token),
    )


async def test_upload_parses_sections_and_supports_versions(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    first = await _upload(client, token, "My CV.docx", CV_DOCX)
    assert first.status_code == 201, first.text
    doc = first.json()
    assert (doc["name"], doc["extension"], doc["version"]) == ("My CV", "docx", 1)

    parsed = (await client.get(f"/documents/{doc['id']}/parsed", headers=bearer(token))).json()
    headings = [s["heading"] for s in parsed["sections"]]
    assert "Experience" in headings and "Skills" in headings

    second = await _upload(client, token, "My CV v2.docx", CV_DOCX, group_id=doc["group_id"])
    assert second.json()["version"] == 2
    listing = (await client.get("/documents", headers=bearer(token))).json()
    assert listing["total"] == 1 and listing["items"][0]["version"] == 2
    versions = (await client.get(f"/documents/{doc['id']}/versions", headers=bearer(token))).json()
    assert [v["version"] for v in versions] == [2, 1]

    await client.delete(f"/documents/{second.json()['id']}", headers=bearer(token))
    listing = (await client.get("/documents", headers=bearer(token))).json()
    assert listing["items"][0]["version"] == 1, "previous version is promoted to latest"


async def test_listing_sorts_by_requested_column(
    client: httpx.AsyncClient, user_account: Account
) -> None:
    token = await login(client, user_account)
    for name, body in (("Beta.txt", b"bb"), ("alpha.txt", b"a"), ("Gamma.txt", b"ccc")):
        assert (await _upload(client, token, name, body)).status_code == 201

    async def names(**query: str) -> list[str]:
        listing = await client.get("/documents", params=query, headers=bearer(token))
        assert listing.status_code == 200, listing.text
        return [d["name"] for d in listing.json()["items"]]

    assert await names() == ["Gamma", "alpha", "Beta"], "newest first by default"
    assert await names(sort="size", order="asc") == ["alpha", "Beta", "Gamma"]
    assert await names(sort="size", order="desc") == ["Gamma", "Beta", "alpha"]
    assert await names(sort="name", order="asc") == ["alpha", "Beta", "Gamma"]
    bad = await client.get("/documents", params={"sort": "storage_key"}, headers=bearer(token))
    assert bad.status_code == 422


async def test_documents_are_private_to_their_owner(
    client: httpx.AsyncClient, user_account: Account, admin_account: Account
) -> None:
    owner_token = await login(client, user_account)
    doc = (await _upload(client, owner_token, "cv.docx", CV_DOCX)).json()
    other_token = await login(client, admin_account)
    for path in ("", "/content", "/parsed", "/versions"):
        response = await client.get(f"/documents/{doc['id']}{path}", headers=bearer(other_token))
        assert response.status_code == 404
    assert (
        await client.delete(f"/documents/{doc['id']}", headers=bearer(other_token))
    ).status_code == 404


async def test_download_and_convert(client: httpx.AsyncClient, user_account: Account) -> None:
    token = await login(client, user_account)
    doc = (await _upload(client, token, "cv.docx", CV_DOCX)).json()
    content = await client.get(
        f"/documents/{doc['id']}/content", params={"download": True}, headers=bearer(token)
    )
    assert content.content == CV_DOCX
    assert content.headers["content-disposition"].startswith("attachment")

    detail = (await client.get(f"/documents/{doc['id']}", headers=bearer(token))).json()
    assert "pdf" in detail["conversion_targets"]
    converted = await client.post(
        f"/documents/{doc['id']}/convert", json={"target": "pdf"}, headers=bearer(token)
    )
    assert converted.status_code == 201
    assert converted.json()["extension"] == "pdf"
    pdf = await client.get(f"/documents/{converted.json()['id']}/content", headers=bearer(token))
    assert pdf.content.startswith(b"%PDF-")


async def test_admin_previews_seeded_templates(
    client: httpx.AsyncClient, admin_account: Account, user_account: Account
) -> None:
    user_token = await login(client, user_account)
    assert (
        await client.get("/admin/document-templates", headers=bearer(user_token))
    ).status_code == 403

    token = await login(client, admin_account)
    templates = (await client.get("/admin/document-templates", headers=bearer(token))).json()
    keys = {t["key"] for t in templates}
    assert {"cv_classic", "cv_modern", "cover_letter_standard"} <= keys
    cv = next(t for t in templates if t["key"] == "cv_classic")
    preview = await client.get(
        f"/admin/document-templates/{cv['id']}/preview",
        params={"format": "pdf"},
        headers=bearer(token),
    )
    assert preview.content.startswith(b"%PDF-")


async def test_invalid_template_body_is_rejected(
    client: httpx.AsyncClient, admin_account: Account
) -> None:
    token = await login(client, admin_account)
    response = await client.post(
        "/admin/document-templates",
        json={"key": "broken", "name": "Broken", "kind": "cv", "body": "{% for x in %}"},
        headers=bearer(token),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_template"
