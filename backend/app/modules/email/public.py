from datetime import datetime
from typing import Protocol

from app.modules.email.schemas import AccountView, MessageView


class EmailPort(Protocol):
    async def account(self, user_id: str) -> AccountView | None: ...

    async def list_messages(
        self, user_id: str, application_id: str | None, limit: int
    ) -> list[MessageView]: ...

    async def count_sent(self, since: datetime) -> int: ...

    async def send_to_self(self, user_id: str, subject: str, body: str) -> bool: ...


__all__ = ["AccountView", "EmailPort", "MessageView"]
