from datetime import datetime

from app.core.repository import MongoModel
from app.modules.users.public import UserStatus


class UserDocument(MongoModel):
    email: str
    full_name: str
    password_hash: str
    roles: list[str]
    status: UserStatus
    must_change_password: bool
    token_version: int
    feature_flags: dict[str, bool]
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None = None
    password_changed_at: datetime | None = None
