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
    matches_keywords,
    parse_datetime,
    require,
    to_float,
)

BASE_URL = ConfigField(key="base_url", label="API URL", required=True)


@job_sources.register("remotive")
class RemotiveSource(JobSource):
    key = "remotive"
    name = "Remotive"
    description = "Curated remote jobs (tech, product, design). Free public API."
    website = "https://remotive.com"
    attribution = "Jobs from Remotive. Each job links back to its original Remotive posting."
    fields = [BASE_URL]
    capabilities = SourceCapabilities(remote_only=True)

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        params: dict[str, Any] = {"limit": ctx.max_results}
        if query.keywords:
            params["search"] = query.keywords
        response = await ctx.http.get(require(ctx.config, "base_url"), params=params)
        response.raise_for_status()
        return [
            JobPostingData(
                title=item["title"],
                company=item.get("company_name") or "Unknown",
                location=item.get("candidate_required_location") or "Remote",
                work_mode=WorkMode.REMOTE,
                employment_type=item.get("job_type"),
                description=clean_description(item.get("description"), ctx.description_max_chars),
                url=item["url"],
                posted_at=parse_datetime(item.get("publication_date")),
                tags=list(item.get("tags") or []),
                source=self.key,
                external_id=str(item["id"]),
            )
            for item in response.json().get("jobs", [])[: ctx.max_results]
        ]


@job_sources.register("remoteok")
class RemoteOkSource(JobSource):
    key = "remoteok"
    name = "Remote OK"
    description = "Large remote job board. Free public API (attribution required)."
    website = "https://remoteok.com"
    attribution = "Jobs from Remote OK (remoteok.com). Each job links back to Remote OK."
    fields = [BASE_URL]
    capabilities = SourceCapabilities(remote_only=True)

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        response = await ctx.http.get(require(ctx.config, "base_url"))
        response.raise_for_status()
        results = []
        for item in response.json():
            if "position" not in item:
                continue
            tags = list(item.get("tags") or [])
            if not matches_keywords(
                query.keywords, item.get("position"), " ".join(tags), item.get("company")
            ):
                continue
            results.append(
                JobPostingData(
                    title=item["position"].strip(),
                    company=(item.get("company") or "Unknown").strip(),
                    location=item.get("location") or "Remote",
                    work_mode=WorkMode.REMOTE,
                    description=clean_description(
                        item.get("description"), ctx.description_max_chars
                    ),
                    url=item.get("url") or item.get("apply_url"),
                    salary_min=to_float(item.get("salary_min")) or None,
                    salary_max=to_float(item.get("salary_max")) or None,
                    salary_currency="USD" if item.get("salary_min") else None,
                    salary_period="year" if item.get("salary_min") else None,
                    posted_at=parse_datetime(item.get("date") or item.get("epoch")),
                    tags=tags,
                    source=self.key,
                    external_id=str(item.get("id")),
                )
            )
            if len(results) >= ctx.max_results:
                break
        return results


@job_sources.register("arbeitnow")
class ArbeitnowSource(JobSource):
    key = "arbeitnow"
    name = "Arbeitnow"
    description = "Jobs from European companies, many remote and visa-sponsored. Free public API."
    website = "https://www.arbeitnow.com"
    attribution = "Jobs from Arbeitnow."
    fields = [BASE_URL, ConfigField(key="pages", label="Pages to scan", kind=FieldKind.NUMBER)]

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        results: list[JobPostingData] = []
        pages = int(ctx.config.get("pages") or 1)
        for page in range(1, pages + 1):
            response = await ctx.http.get(require(ctx.config, "base_url"), params={"page": page})
            response.raise_for_status()
            for item in response.json().get("data", []):
                tags = list(item.get("tags") or []) + list(item.get("job_types") or [])
                if not matches_keywords(
                    query.keywords, item.get("title"), " ".join(tags), item.get("description")
                ):
                    continue
                results.append(
                    JobPostingData(
                        title=item["title"],
                        company=item.get("company_name") or "Unknown",
                        location=item.get("location"),
                        work_mode=infer_work_mode(
                            item.get("location"), remote_flag=item.get("remote")
                        ),
                        employment_type=", ".join(item.get("job_types") or []) or None,
                        description=clean_description(
                            item.get("description"), ctx.description_max_chars
                        ),
                        url=item["url"],
                        posted_at=parse_datetime(item.get("created_at")),
                        tags=tags,
                        source=self.key,
                        external_id=item.get("slug") or item["url"],
                    )
                )
                if len(results) >= ctx.max_results:
                    return results
        return results
