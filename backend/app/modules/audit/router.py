from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.auth import require_permissions
from app.core.container import provide
from app.core.pagination import Page, PageParamsDep
from app.modules.audit.permissions import AUDIT_READ
from app.modules.audit.public import AuditEntry, AuditFilters, AuditPort

admin_router = APIRouter(prefix="/audit-logs", tags=["admin: audit"])

AuditDep = Annotated[AuditPort, Depends(provide(AuditPort))]


@admin_router.get(
    "",
    response_model=Page[AuditEntry],
    dependencies=[Depends(require_permissions(AUDIT_READ))],
)
async def search_audit_logs(
    audit: AuditDep,
    params: PageParamsDep,
    actor_id: Annotated[str | None, Query()] = None,
    action: Annotated[str | None, Query()] = None,
    target_type: Annotated[str | None, Query()] = None,
    target_id: Annotated[str | None, Query()] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
) -> Page[AuditEntry]:
    filters = AuditFilters(
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        date_from=date_from,
        date_to=date_to,
    )
    return await audit.search(filters, params)
