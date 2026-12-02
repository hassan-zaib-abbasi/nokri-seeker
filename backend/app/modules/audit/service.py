import structlog

from app.core.clock import utcnow
from app.core.pagination import Page, PageParams
from app.core.request_context import get_activity_source
from app.modules.audit.public import AuditEntry, AuditFilters, AuditRecord
from app.modules.audit.repository import AuditRepository

logger = structlog.get_logger("audit")


class AuditService:
    def __init__(self, repository: AuditRepository) -> None:
        self._repository = repository

    async def record(self, entry: AuditRecord) -> None:
        data = entry.model_dump()
        data["changes"] = {"source": get_activity_source(), **data["changes"]}
        await self._repository.insert({**data, "created_at": utcnow()})

    async def record_quietly(self, entry: AuditRecord) -> None:
        try:
            await self.record(entry)
        except Exception:
            logger.exception("audit_record_failed", action=entry.action)

    async def search(self, filters: AuditFilters, params: PageParams) -> Page[AuditEntry]:
        logs, total = await self._repository.search(filters, params)
        return Page(
            items=[AuditEntry.model_validate(log, from_attributes=True) for log in logs],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )
