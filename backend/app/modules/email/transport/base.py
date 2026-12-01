from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from app.core.config import Settings
from app.core.registry import Registry


class Security(str, Enum):
    SSL = "ssl"
    STARTTLS = "starttls"
    NONE = "none"


@dataclass(frozen=True)
class MailServer:
    host: str
    port: int
    username: str
    password: str
    security: Security


@dataclass(frozen=True)
class Attachment:
    filename: str
    mime: str
    data: bytes


@dataclass(frozen=True)
class OutgoingMessage:
    from_name: str
    from_address: str
    to: list[tuple[str, str]]
    cc: list[tuple[str, str]]
    subject: str
    body: str
    message_id: str
    in_reply_to: str | None = None
    references: list[str] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)


@dataclass(frozen=True)
class IncomingHeader:
    uid: str
    message_id: str | None
    in_reply_to: str | None
    references: list[str]
    from_address: str
    from_name: str
    subject: str
    date: datetime | None


@dataclass(frozen=True)
class IncomingMessage:
    header: IncomingHeader
    body: str


class EmailTransportError(Exception):
    """Connection, login or protocol failure; the message is safe to show to the user."""


class EmailSender(ABC):
    name: str

    @classmethod
    @abstractmethod
    def from_settings(cls, settings: Settings) -> "EmailSender": ...

    @abstractmethod
    async def verify(self, server: MailServer) -> None: ...

    @abstractmethod
    async def send(self, server: MailServer, message: OutgoingMessage) -> None: ...


class MailboxReader(ABC):
    name: str

    @classmethod
    @abstractmethod
    def from_settings(cls, settings: Settings) -> "MailboxReader": ...

    @abstractmethod
    async def verify(self, server: MailServer) -> None: ...

    @abstractmethod
    async def fetch(
        self,
        server: MailServer,
        since: datetime,
        limit: int,
        wanted: Callable[[IncomingHeader], bool],
    ) -> list[IncomingMessage]:
        """Read headers newest first without marking mail read; return bodies of wanted ones."""


email_senders: Registry[type[EmailSender]] = Registry("email sender")
mailbox_readers: Registry[type[MailboxReader]] = Registry("mailbox reader")
