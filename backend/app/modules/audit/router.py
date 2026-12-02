from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.auth import CurrentPrincipal, require_permissions
from app.core.container import provide
from app.core.pagination import Page, PageParamsDep
from app.modules.audit.permissions import AUDIT_READ
from app.modules.audit.public import AuditEntry, AuditFilters, AuditPort

admin_router = APIRouter(prefix="/audit-logs", tags=["admin: audit"])
router = APIRouter(prefix="/activity", tags=["activity"])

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


@router.get("", response_model=Page[AuditEntry])
async def my_activity(
    principal: CurrentPrincipal,
    audit: AuditDep,
    params: PageParamsDep,
    category: Annotated[str | None, Query(max_length=40, pattern=r"^[a-z_]+$")] = None,
    source: Annotated[str | None, Query(max_length=20, pattern=r"^[a-z-]+$")] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
) -> Page[AuditEntry]:
    """The signed-in user's own activity. Only entries where they are the actor are visible."""
    filters = AuditFilters(
        actor_id=principal.user_id,
        action_prefix=f"{category}." if category else None,
        source=source,
        date_from=date_from,
        date_to=date_to,
    )
    return await audit.search(filters, params)
