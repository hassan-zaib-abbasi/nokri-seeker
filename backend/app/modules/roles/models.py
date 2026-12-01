from datetime import datetime

from app.core.repository import MongoModel


class RoleDocument(MongoModel):
    key: str
    name: str
    description: str
    permissions: list[str]
    is_system: bool
    created_at: datetime
    updated_at: datetime
