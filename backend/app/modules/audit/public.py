from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel

from app.core.pagination import Page, PageParams


class AuditEntry(BaseModel):
    id: str
    actor_id: str
    actor_email: str
    action: str
    target_type: str
    target_id: str | None
    changes: dict[str, Any]
    ip: str | None
    created_at: datetime


class AuditFilters(BaseModel):
    actor_id: str | None = None
    action: str | None = None
    target_type: str | None = None
    target_id: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    action_prefix: str | None = None
    source: str | None = None


class AuditRecord(BaseModel):
    actor_id: str
    actor_email: str = ""
    action: str
    target_type: str
    target_id: str | None = None
    changes: dict[str, Any] = {}
    ip: str | None = None


class AuditPort(Protocol):
    async def record(self, entry: AuditRecord) -> None:
        """Store an entry. `changes["source"]` defaults to the current activity source."""
        ...

    async def record_quietly(self, entry: AuditRecord) -> None:
        """Like `record`, but a storage failure is logged instead of failing the caller."""
        ...

    async def search(self, filters: AuditFilters, params: PageParams) -> Page[AuditEntry]: ...
