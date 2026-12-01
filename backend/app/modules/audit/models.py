from datetime import datetime
from typing import Any

from app.core.repository import MongoModel


class AuditLogDocument(MongoModel):
    actor_id: str
    actor_email: str
    action: str
    target_type: str
    target_id: str | None
    changes: dict[str, Any]
    ip: str | None
    created_at: datetime
