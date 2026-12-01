from typing import Any

from app.modules.jobs.models import (
    ConfigField,
    FieldKind,
    JobPostingData,
    JobQuery,
    SourceCapabilities,
    WorkMode,
)
from app.modules.jobs.sources.base import (
    JobSource,
    SourceContext,
    clean_description,
    infer_work_mode,
    job_sources,
    parse_datetime,
    require,
    to_float,
)

JSEARCH_DATE_BUCKETS = ((1, "today"), (3, "3days"), (7, "week"), (31, "month"))


@job_sources.register("jsearch")
class JSearchSource(JobSource):
    key = "jsearch"
    name = "JSearch (RapidAPI)"
    description = (
        "Aggregates Google for Jobs, which includes listings from LinkedIn, Indeed, Glassdoor, "
        "Rozee.pk and company sites. Requires a RapidAPI key (free tier available)."
    )
    website = "https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch"
    attribution = "Listings aggregated by JSearch; apply links go to the original publisher."
    fields = [
        ConfigField(key="base_url", label="API URL", required=True),
        ConfigField(key="rapidapi_host", label="RapidAPI host", required=True),
        ConfigField(
            key="api_key",
            label="RapidAPI key",
            kind=FieldKind.SECRET,
            required=True,
            user_overridable=True,
            help="From your RapidAPI dashboard",
        ),
        ConfigField(key="country", label="Default country code", help="e.g. pk, us, gb"),
    ]
    capabilities = SourceCapabilities(location_filter=True, date_filter=True)

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        text = query.keywords or "jobs"
        if query.location:
            text = f"{text} in {query.location}"
        params: dict[str, Any] = {
            "query": text,
            "page": 1,
            "num_pages": 1,
            "date_posted": next((b for d, b in JSEARCH_DATE_BUCKETS if query.days <= d), "all"),
        }
        if query.work_modes == [WorkMode.REMOTE]:
            params["work_from_home"] = "true"
        if ctx.config.get("country"):
            params["country"] = ctx.config["country"]
        response = await ctx.http.get(
            require(ctx.config, "base_url"),
            params=params,
            headers={
                "X-RapidAPI-Key": require(ctx.config, "api_key"),
                "X-RapidAPI-Host": require(ctx.config, "rapidapi_host"),
            },
        )
        response.raise_for_status()
        results = []
        for item in response.json().get("data", [])[: ctx.max_results]:
            location = (
                ", ".join(p for p in (item.get("job_city"), item.get("job_country")) if p) or None
            )
            results.append(
                JobPostingData(
                    title=item["job_title"],
                    company=item.get("employer_name") or "Unknown",
                    location=location,
                    work_mode=infer_work_mode(location, remote_flag=item.get("job_is_remote")),
                    employment_type=item.get("job_employment_type"),
                    description=clean_description(
                        item.get("job_description"), ctx.description_max_chars
                    ),
                    url=item.get("job_apply_link") or item.get("job_google_link"),
                    salary_min=to_float(item.get("job_min_salary")),
                    salary_max=to_float(item.get("job_max_salary")),
                    salary_currency=item.get("job_salary_currency"),
                    salary_period=(item.get("job_salary_period") or "").lower() or None,
                    posted_at=parse_datetime(item.get("job_posted_at_datetime_utc")),
                    tags=[t for t in [item.get("job_publisher")] if t],
                    source=self.key,
                    external_id=str(item.get("job_id")),
                )
            )
        return results


@job_sources.register("jooble")
class JoobleSource(JobSource):
    key = "jooble"
    name = "Jooble"
    description = (
        "Job search engine with wide coverage, including Pakistan. Free API key on request."
    )
    website = "https://jooble.org/api/about"
    attribution = "Jobs by Jooble."
    fields = [
        ConfigField(key="base_url", label="API URL", required=True),
        ConfigField(
            key="api_key",
            label="Jooble API key",
            kind=FieldKind.SECRET,
            required=True,
            user_overridable=True,
        ),
    ]
    capabilities = SourceCapabilities(location_filter=True)

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        url = f"{str(require(ctx.config, 'base_url')).rstrip('/')}/{require(ctx.config, 'api_key')}"
        body = {"keywords": query.keywords, "location": query.location or "", "page": 1}
        response = await ctx.http.post(url, json=body)
        response.raise_for_status()
        return [
            JobPostingData(
                title=item["title"],
                company=item.get("company") or "Unknown",
                location=item.get("location"),
                work_mode=infer_work_mode(
                    item.get("location"), item.get("type"), item.get("title")
                ),
                employment_type=item.get("type") or None,
                description=clean_description(item.get("snippet"), ctx.description_max_chars),
                url=item["link"],
                posted_at=parse_datetime(item.get("updated")),
                tags=[t for t in [item.get("source")] if t],
                source=self.key,
                external_id=str(item.get("id") or item["link"]),
            )
            for item in response.json().get("jobs", [])[: ctx.max_results]
        ]
