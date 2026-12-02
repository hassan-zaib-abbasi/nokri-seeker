"""Apply to a job by email from a user's connected mailbox, tracked end to end.

Usage (from backend/):
    .venv\\Scripts\\python scripts\\email_apply.py --email you@example.com --file job.json [--send]

job.json:
    {"title", "company", "url"?, "location"?, "work_mode"?, "salary"?, "platform"?,
     "to": "hr@company.com", "to_name"?, "subject", "body", "cv": "<CV name in Documents>",
     "note"?}

Without --send it only prints what would be sent. With --send it:
  1. tracks the job as an application (status applied, channel email, CV attached),
  2. creates the email with the CV attached and sends it through the user's own SMTP account,
  3. links the email to the application, so reply checks match it (and it shows in Activity).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import bootstrap
from app.core.config import get_settings
from app.core.pagination import PageParams
from app.modules.applications.public import ApplicationStatus, Channel, JobSnapshot
from app.modules.applications.service import ApplicationsService, CreateApplication
from app.modules.documents.public import DocumentKind, DocumentsPort
from app.modules.email.public import EmailPort, MessageInput, Recipient
from app.modules.users.public import UserFilters, UsersPort


async def _run(email: str, job: dict[str, Any], send: bool) -> None:
    settings = get_settings()
    container, manifests = bootstrap.build(settings)
    await bootstrap.start(container, manifests)
    try:
        users = container.resolve(UsersPort)  # type: ignore[type-abstract]
        page = await users.list(UserFilters(search=email), PageParams(page=1, page_size=5))
        user = next((u for u in page.items if u.email.lower() == email.lower()), None)
        if user is None:
            raise SystemExit(f"No user with email {email}")
        documents = container.resolve(DocumentsPort)  # type: ignore[type-abstract]
        cvs = await documents.search(
            user.id, DocumentKind.CV, None, PageParams(page=1, page_size=100)
        )
        cv = next((d for d in cvs.items if d.name.lower() == job["cv"].lower()), None)
        if cv is None:
            raise SystemExit(f"No CV named {job['cv']!r} in Documents")

        print(f"To: {job['to']}\nSubject: {job['subject']}\nAttach: {cv.name}.{cv.extension}\n")
        print(job["body"])
        if not send:
            print("\n(dry run: nothing sent; add --send)")
            return

        apps = container.resolve(ApplicationsService)
        existing = await apps.search(user.id, [], None, PageParams(page=1, page_size=500))
        pair = (job["title"].lower(), job["company"].lower())
        if any((a.job.title.lower(), a.job.company.lower()) == pair for a in existing.items):
            raise SystemExit("Already tracked: not sending a second application")
        application = await apps.create(
            user.id,
            CreateApplication(
                job=JobSnapshot(
                    title=job["title"],
                    company=job["company"],
                    location=job.get("location"),
                    url=job.get("url"),
                    work_mode=job.get("work_mode"),
                    salary=job.get("salary"),
                ),
                platform=job.get("platform", "email"),
                channel=Channel.EMAIL,
                status=ApplicationStatus.APPLIED,
                note=job.get("note"),
            ),
        )
        await apps.attach(user.id, application.id, "cv_document_id", cv.id, "cv_attached")

        mail = container.resolve(EmailPort)  # type: ignore[type-abstract]
        message = await mail.create(
            user.id,
            MessageInput(
                application_id=application.id,
                to=[Recipient(name=job.get("to_name", ""), email=job["to"])],
                subject=job["subject"],
                body=job["body"],
                attachment_ids=[cv.id],
            ),
        )
        sent = await mail.send(user.id, message.id, confirm=True)
        print(f"\n{sent.status.upper()}: application {application.id}, email {sent.id}")
        if sent.error:
            print(f"error: {sent.error}")
    finally:
        await bootstrap.stop(container, manifests)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--send", action="store_true")
    args = parser.parse_args()
    asyncio.run(_run(args.email, json.loads(args.file.read_text("utf-8")), args.send))


if __name__ == "__main__":
    main()
