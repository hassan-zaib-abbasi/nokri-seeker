from datetime import datetime

from app.core.repository import MongoModel


class RefreshTokenDocument(MongoModel):
    token_hash: str
    family_id: str
    user_id: str
    token_version: int
    expires_at: datetime
    created_at: datetime
    revoked_at: datetime | None = None
    revoked_reason: str | None = None
    replaced_by: str | None = None
    ip: str | None = None
    user_agent: str | None = None
