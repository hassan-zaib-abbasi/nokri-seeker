import asyncio

from app.core.logging import get_logger
from app.modules.jobs.models import (
    ConfigField,
    FieldKind,
    JobPostingData,
    JobQuery,
)
from app.modules.jobs.sources.base import (
    JobSource,
    SourceContext,
    clean_description,
    infer_work_mode,
    job_sources,
    matches_keywords,
    parse_datetime,
    require,
)

logger = get_logger(__name__)


def _companies(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [v.strip() for v in str(value or "").split(",") if v.strip()]


@job_sources.register("greenhouse")
class GreenhouseSource(JobSource):
    key = "greenhouse"
    name = "Greenhouse company boards"
    description = "Official public job boards of companies that hire with Greenhouse."
    website = "https://developers.greenhouse.io/job-board.html"
    fields = [
        ConfigField(
            key="base_url",
            label="API URL template",
            required=True,
            help="Use {board} where the company board token goes",
        ),
        ConfigField(
            key="boards",
            label="Company board tokens",
            kind=FieldKind.LIST,
            required=True,
            user_overridable=True,
            help="e.g. gitlab, airbnb (from boards.greenhouse.io/<token>)",
        ),
    ]

    async def _board(self, board: str, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        url = str(require(ctx.config, "base_url")).format(board=board)
        response = await ctx.http.get(url, params={"content": "true"})
        response.raise_for_status()
        results = []
        for item in response.json().get("jobs", []):
            location = (item.get("location") or {}).get("name")
            if not matches_keywords(query.keywords, item.get("title"), location):
                continue
            results.append(
                JobPostingData(
                    title=item["title"],
                    company=item.get("company_name") or board,
                    location=location,
                    work_mode=infer_work_mode(location, item.get("title")),
                    description=clean_description(item.get("content"), ctx.description_max_chars),
                    url=item["absolute_url"],
                    posted_at=parse_datetime(item.get("first_published") or item.get("updated_at")),
                    source=self.key,
                    external_id=f"{board}:{item['id']}",
                )
            )
        return results

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        boards = _companies(require(ctx.config, "boards"))
        batches = await asyncio.gather(
            *(self._board(b, query, ctx) for b in boards), return_exceptions=True
        )
        results: list[JobPostingData] = []
        for board, batch in zip(boards, batches, strict=True):
            if isinstance(batch, BaseException):
                logger.warning("greenhouse_board_failed", board=board, error=str(batch))
                continue
            results.extend(batch)
        return results[: ctx.max_results]


@job_sources.register("lever")
class LeverSource(JobSource):
    key = "lever"
    name = "Lever company boards"
    description = "Official public postings of companies that hire with Lever."
    website = "https://github.com/lever/postings-api"
    fields = [
        ConfigField(
            key="base_url",
            label="API URL template",
            required=True,
            help="Use {company} where the company slug goes",
        ),
        ConfigField(
            key="companies",
            label="Company slugs",
            kind=FieldKind.LIST,
            required=True,
            user_overridable=True,
            help="e.g. netflix (from jobs.lever.co/<slug>)",
        ),
    ]

    async def _company(
        self, company: str, query: JobQuery, ctx: SourceContext
    ) -> list[JobPostingData]:
        url = str(require(ctx.config, "base_url")).format(company=company)
        response = await ctx.http.get(url, params={"mode": "json"})
        response.raise_for_status()
        results = []
        for item in response.json():
            categories = item.get("categories") or {}
            location = categories.get("location")
            if not matches_keywords(
                query.keywords, item.get("text"), categories.get("team"), location
            ):
                continue
            results.append(
                JobPostingData(
                    title=item["text"],
                    company=company,
                    location=location,
                    work_mode=infer_work_mode(item.get("workplaceType"), location),
                    employment_type=categories.get("commitment"),
                    description=clean_description(
                        item.get("descriptionPlain") or item.get("description"),
                        ctx.description_max_chars,
                    ),
                    url=item["hostedUrl"],
                    posted_at=parse_datetime(item.get("createdAt")),
                    tags=[t for t in [categories.get("team")] if t],
                    source=self.key,
                    external_id=f"{company}:{item['id']}",
                )
            )
        return results

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        companies = _companies(require(ctx.config, "companies"))
        batches = await asyncio.gather(
            *(self._company(c, query, ctx) for c in companies), return_exceptions=True
        )
        results: list[JobPostingData] = []
        for company, batch in zip(companies, batches, strict=True):
            if isinstance(batch, BaseException):
                logger.warning("lever_company_failed", company=company, error=str(batch))
                continue
            results.extend(batch)
        return results[: ctx.max_results]
