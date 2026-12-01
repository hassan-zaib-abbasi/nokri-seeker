from app.core.clock import utcnow
from app.core.pagination import Page, PageParams
from app.modules.audit.public import AuditEntry, AuditFilters, AuditRecord
from app.modules.audit.repository import AuditRepository


class AuditService:
    def __init__(self, repository: AuditRepository) -> None:
        self._repository = repository

    async def record(self, entry: AuditRecord) -> None:
        await self._repository.insert({**entry.model_dump(), "created_at": utcnow()})

    async def search(self, filters: AuditFilters, params: PageParams) -> Page[AuditEntry]:
        logs, total = await self._repository.search(filters, params)
        return Page(
            items=[AuditEntry.model_validate(log, from_attributes=True) for log in logs],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )
