from collections.abc import Callable
from datetime import datetime

import structlog

from app.core.config import Settings
from app.modules.email.transport.base import (
    EmailSender,
    IncomingHeader,
    IncomingMessage,
    MailboxReader,
    MailServer,
    OutgoingMessage,
    email_senders,
    mailbox_readers,
)

log = structlog.get_logger(__name__)


@email_senders.register("log")
class LogSender(EmailSender):
    """Local testing: nothing leaves the machine, the message summary goes to the server log."""

    name = "log"

    @classmethod
    def from_settings(cls, settings: Settings) -> "LogSender":
        return cls()

    async def verify(self, server: MailServer) -> None:
        log.info("email.verify", host=server.host, username=server.username)

    async def send(self, server: MailServer, message: OutgoingMessage) -> None:
        log.info(
            "email.sent_to_log",
            to=[address for _, address in message.to],
            subject=message.subject,
            attachments=[a.filename for a in message.attachments],
            message_id=message.message_id,
        )


@mailbox_readers.register("none")
class NoReader(MailboxReader):
    name = "none"

    @classmethod
    def from_settings(cls, settings: Settings) -> "NoReader":
        return cls()

    async def verify(self, server: MailServer) -> None:
        return None

    async def fetch(
        self,
        server: MailServer,
        since: datetime,
        limit: int,
        wanted: Callable[[IncomingHeader], bool],
    ) -> list[IncomingMessage]:
        return []
