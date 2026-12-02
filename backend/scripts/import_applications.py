"""Import externally made job applications into a user's Applications pipeline.

Usage (from backend/):
    .venv\\Scripts\\python scripts\\import_applications.py --email you@example.com --file apps.json

The JSON file is a list of objects:
    {"title", "company", "location", "url", "platform", "channel" ("link"|"email"|"other"),
     "status" ("applied"|"saved"|...), "applied_at" ("YYYY-MM-DD", optional), "note" (optional),
     "salary" (optional), "work_mode" (optional),
     "cv" (optional: name of the CV in Documents that was sent, e.g. "Hassan_..._PHP_Laravel")}

Rows whose URL (or title + company) is already tracked are skipped, so re-running is safe.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import bootstrap
from app.core.config import get_settings
from app.core.pagination import PageParams
from app.modules.applications.public import ApplicationStatus, Channel, JobSnapshot
from app.modules.applications.service import ApplicationsService, CreateApplication
from app.modules.documents.public import DocumentKind, DocumentsPort
from app.modules.users.public import UserFilters, UsersPort


async def _run(email: str, rows: list[dict[str, Any]]) -> None:
    settings = get_settings()
    container, manifests = bootstrap.build(settings)
    await bootstrap.start(container, manifests)
    try:
        users = container.resolve(UsersPort)  # type: ignore[type-abstract]
        page = await users.list(UserFilters(search=email), PageParams(page=1, page_size=5))
        match = next((u for u in page.items if u.email.lower() == email.lower()), None)
        if match is None:
            raise SystemExit(f"No user with email {email}")
        service = container.resolve(ApplicationsService)
        existing = await service.search(match.id, [], None, PageParams(page=1, page_size=500))
        seen_urls = {a.job.url for a in existing.items if a.job.url}
        seen_pairs = {(a.job.title.lower(), a.job.company.lower()) for a in existing.items}
        documents = container.resolve(DocumentsPort)  # type: ignore[type-abstract]
        cvs = await documents.search(
            match.id, DocumentKind.CV, None, PageParams(page=1, page_size=100)
        )
        cv_ids = {d.name.lower(): d.id for d in cvs.items}
        created = skipped = 0
        for row in rows:
            url = row.get("url")
            pair = (row["title"].lower(), row["company"].lower())
            if (url and url in seen_urls) or pair in seen_pairs:
                skipped += 1
                continue
            view = await service.create(
                match.id,
                CreateApplication(
                    job=JobSnapshot(
                        title=row["title"],
                        company=row["company"],
                        location=row.get("location"),
                        url=url,
                        work_mode=row.get("work_mode"),
                        salary=row.get("salary"),
                        description=row.get("description"),
                    ),
                    platform=row.get("platform"),
                    channel=Channel(row.get("channel", "link")),
                    status=ApplicationStatus(row.get("status", "applied")),
                    note=row.get("note"),
                ),
            )
            applied_at = row.get("applied_at")
            if applied_at and view.status is ApplicationStatus.APPLIED:
                when = datetime.strptime(applied_at, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                await service.set_status(match.id, view.id, ApplicationStatus.APPLIED, None, when)
            cv = row.get("cv")
            if cv:
                cv_id = cv_ids.get(cv.lower())
                if cv_id is None:
                    print(f"  warning: no CV named {cv!r} in Documents; not attached")
                else:
                    await service.attach(match.id, view.id, "cv_document_id", cv_id, "cv_attached")
            created += 1
            print(f"created: {row['title']} @ {row['company']}")
        print(f"done: {created} created, {skipped} skipped (already tracked)")
    finally:
        await bootstrap.stop(container, manifests)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--file", required=True, type=Path)
    args = parser.parse_args()
    rows = json.loads(args.file.read_text(encoding="utf-8"))
    asyncio.run(_run(args.email, rows))


if __name__ == "__main__":
    main()
