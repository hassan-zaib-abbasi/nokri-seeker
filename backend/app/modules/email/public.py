from datetime import datetime
from typing import Protocol

from app.modules.email.schemas import (
    AccountView,
    DraftRequest,
    EmailKind,
    MessageInput,
    MessageView,
    Recipient,
    ReplyCheckResult,
)


class EmailPort(Protocol):
    async def account(self, user_id: str) -> AccountView | None: ...

    async def list_messages(
        self, user_id: str, application_id: str | None, limit: int
    ) -> list[MessageView]: ...

    async def count_sent(self, since: datetime) -> int: ...

    async def send_to_self(self, user_id: str, subject: str, body: str) -> bool: ...

    async def get(self, user_id: str, message_id: str) -> MessageView: ...

    async def create(self, user_id: str, data: MessageInput) -> MessageView: ...

    async def draft(self, user_id: str, request: DraftRequest) -> MessageView: ...

    async def send(self, user_id: str, message_id: str, confirm: bool) -> MessageView: ...

    async def check_replies(self, user_id: str, application_id: str | None) -> ReplyCheckResult: ...


__all__ = [
    "AccountView",
    "DraftRequest",
    "EmailKind",
    "EmailPort",
    "MessageInput",
    "MessageView",
    "Recipient",
    "ReplyCheckResult",
]
