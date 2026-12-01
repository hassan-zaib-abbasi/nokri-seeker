from typing import Any

from app.modules.jobs.models import (
    ConfigField,
    FieldKind,
    JobPostingData,
    JobQuery,
    SourceCapabilities,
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

MAPPING_HELP = "Dotted path in each item, e.g. company.name"


def dig(item: Any, path: str | None) -> Any:
    if not path:
        return None
    value = item
    for part in path.split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return None
    return value


class ConfigurableJsonSource(JobSource):
    """Any partner JSON API: endpoint, auth header and field mapping come from config, not code."""

    fields = [
        ConfigField(key="base_url", label="Search endpoint URL", required=True),
        ConfigField(
            key="api_key",
            label="API key",
            kind=FieldKind.SECRET,
            required=True,
            user_overridable=True,
        ),
        ConfigField(
            key="auth_header", label="Auth header name", help="e.g. Authorization or X-API-Key"
        ),
        ConfigField(
            key="auth_prefix",
            label="Auth value prefix",
            help="e.g. 'Bearer ' (leave empty for none)",
        ),
        ConfigField(key="keywords_param", label="Keywords query parameter"),
        ConfigField(key="location_param", label="Location query parameter"),
        ConfigField(key="items_path", label="Path to the list of jobs", help="e.g. data.jobs"),
        ConfigField(key="map_title", label="Title field", required=True, help=MAPPING_HELP),
        ConfigField(key="map_company", label="Company field", required=True, help=MAPPING_HELP),
        ConfigField(key="map_url", label="URL field", required=True, help=MAPPING_HELP),
        ConfigField(key="map_id", label="ID field", help=MAPPING_HELP),
        ConfigField(key="map_location", label="Location field", help=MAPPING_HELP),
        ConfigField(key="map_description", label="Description field", help=MAPPING_HELP),
        ConfigField(key="map_posted_at", label="Posted date field", help=MAPPING_HELP),
        ConfigField(key="map_salary_min", label="Salary min field", help=MAPPING_HELP),
        ConfigField(key="map_salary_max", label="Salary max field", help=MAPPING_HELP),
        ConfigField(key="salary_currency", label="Salary currency", help="e.g. PKR"),
    ]
    capabilities = SourceCapabilities(location_filter=True)

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        c = ctx.config
        params: dict[str, Any] = {}
        if c.get("keywords_param") and query.keywords:
            params[c["keywords_param"]] = query.keywords
        if c.get("location_param") and query.location:
            params[c["location_param"]] = query.location
        headers = {}
        if c.get("auth_header"):
            headers[c["auth_header"]] = f"{c.get('auth_prefix') or ''}{require(c, 'api_key')}"
        response = await ctx.http.get(require(c, "base_url"), params=params, headers=headers)
        response.raise_for_status()
        payload = response.json()
        items = dig(payload, c.get("items_path")) if c.get("items_path") else payload
        results = []
        for item in (items or [])[: ctx.max_results]:
            title, company, url = (
                dig(item, c["map_title"]),
                dig(item, c["map_company"]),
                dig(item, c["map_url"]),
            )
            if not (title and url):
                continue
            location = dig(item, c.get("map_location"))
            salary_min = to_float(dig(item, c.get("map_salary_min")))
            results.append(
                JobPostingData(
                    title=str(title),
                    company=str(company or "Unknown"),
                    location=str(location) if location else None,
                    work_mode=infer_work_mode(str(location or ""), str(title)),
                    description=clean_description(
                        dig(item, c.get("map_description")), ctx.description_max_chars
                    ),
                    url=str(url),
                    salary_min=salary_min,
                    salary_max=to_float(dig(item, c.get("map_salary_max"))),
                    salary_currency=c.get("salary_currency") if salary_min else None,
                    posted_at=parse_datetime(dig(item, c.get("map_posted_at"))),
                    source=self.key,
                    external_id=str(dig(item, c.get("map_id")) or url),
                )
            )
        return results


@job_sources.register("rozee")
class RozeeSource(ConfigurableJsonSource):
    key = "rozee"
    name = "Rozee.pk (partner API)"
    description = (
        "Pakistan's largest job portal. Rozee.pk has no public API; enter the endpoint, key and "
        "field mapping from your Rozee partner agreement to enable it."
    )
    website = "https://www.rozee.pk"
    attribution = "Jobs from Rozee.pk."


@job_sources.register("custom_json")
class CustomJsonSource(ConfigurableJsonSource):
    key = "custom_json"
    name = "Custom JSON API"
    description = "Connect any job API you have legitimate access to by mapping its JSON fields."
    website = ""


@job_sources.register("manual")
class ManualImportSource(JobSource):
    key = "manual"
    name = "Manual import"
    description = (
        "Paste a job description (from LinkedIn, Indeed or anywhere) or upload a CSV/JSON file. "
        "AI turns pasted text into a structured job."
    )
    website = ""
    capabilities = SourceCapabilities(searchable=False, keyword_filter=False)

    async def search(self, query: JobQuery, ctx: SourceContext) -> list[JobPostingData]:
        return []
