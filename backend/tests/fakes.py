from collections import deque
from collections.abc import Callable
from datetime import datetime
from typing import ClassVar

from app.core.config import Settings
from app.modules.ai.providers.base import (
    AIProvider,
    AIRequest,
    AIResponse,
    TokenUsage,
    ai_providers,
)
from app.modules.email.transport.base import (
    EmailSender,
    EmailTransportError,
    IncomingHeader,
    IncomingMessage,
    MailboxReader,
    MailServer,
    OutgoingMessage,
)

FAKE_PROVIDER = "fake"
FAKE_MODEL = "fake-model"


@ai_providers.register(FAKE_PROVIDER)
class FakeProvider(AIProvider):
    """Scripted responses for tests; records every request it receives."""

    name = FAKE_PROVIDER
    responses: ClassVar[deque[str]] = deque()
    requests: ClassVar[list[AIRequest]] = []
    usage = TokenUsage(
        input_tokens=1000, output_tokens=500, cache_write_tokens=0, cache_read_tokens=200
    )

    @classmethod
    def from_settings(cls, settings: Settings, api_key: str | None = None) -> "FakeProvider":
        provider = cls()
        provider.api_key = api_key
        return provider

    api_key: str | None = None

    @classmethod
    def script(cls, *responses: str) -> None:
        cls.responses = deque(responses)
        cls.requests = []

    async def complete(self, request: AIRequest) -> AIResponse:
        self.requests.append(request)
        text = self.responses.popleft() if self.responses else "{}"
        return AIResponse(text=text, model=request.model, stop_reason="end_turn", usage=self.usage)


class FakeSender(EmailSender):
    name = "fake"

    def __init__(self) -> None:
        self.sent: list[OutgoingMessage] = []
        self.verified: list[MailServer] = []
        self.fail_with: str | None = None

    @classmethod
    def from_settings(cls, settings: Settings) -> "FakeSender":
        return cls()

    async def verify(self, server: MailServer) -> None:
        if self.fail_with:
            raise EmailTransportError(self.fail_with)
        self.verified.append(server)

    async def send(self, server: MailServer, message: OutgoingMessage) -> None:
        if self.fail_with:
            raise EmailTransportError(self.fail_with)
        self.sent.append(message)


class FakeReader(MailboxReader):
    name = "fake"

    def __init__(self) -> None:
        self.inbox: list[IncomingMessage] = []

    @classmethod
    def from_settings(cls, settings: Settings) -> "FakeReader":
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
        return [m for m in self.inbox if wanted(m.header)]
