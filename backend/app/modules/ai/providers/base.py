from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TypeVar

from app.core.config import Settings
from app.core.errors import AppError
from app.core.registry import Registry


@dataclass(frozen=True)
class SystemBlock:
    text: str
    cache: bool = False


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0


@dataclass(frozen=True)
class AIRequest:
    model: str
    system: list[SystemBlock]
    messages: list[dict[str, Any]]
    max_tokens: int
    effort: str | None = None
    json_schema: dict[str, Any] | None = None
    fallbacks: bool = False
    tools: list[dict[str, Any]] | None = None
    """Client tool definitions; when set the response carries raw content blocks."""


@dataclass(frozen=True)
class AIResponse:
    text: str
    model: str
    stop_reason: str | None
    usage: TokenUsage = field(default_factory=TokenUsage)
    request_id: str | None = None
    content: list[dict[str, Any]] = field(default_factory=list)
    """Every content block as sent by the API (thinking, text, tool_use...), to replay unchanged."""


class AIProviderError(AppError):
    status_code = 502
    code = "ai_provider_error"

    def __init__(
        self,
        message: str,
        *,
        usage: TokenUsage | None = None,
        details: Any = None,
        code: str | None = None,
    ) -> None:
        super().__init__(message, details=details, code=code)
        self.usage = usage or TokenUsage()


class AINotConfiguredError(AIProviderError):
    status_code = 503
    code = "ai_not_configured"


class AISchemaTooLargeError(AIProviderError):
    code = "ai_schema_too_large"


class AIRefusalError(AIProviderError):
    status_code = 422
    code = "ai_refused"


ProviderT = TypeVar("ProviderT", bound="AIProvider")


@dataclass(frozen=True)
class ProviderModel:
    id: str
    display_name: str


class AIProvider(ABC):
    name: str
    key_setting: str | None = None
    """Settings field used as the fallback API key when none is stored in the database."""

    @classmethod
    @abstractmethod
    def from_settings(
        cls: type[ProviderT], settings: Settings, api_key: str | None = None
    ) -> ProviderT: ...

    @classmethod
    def env_api_key(cls, settings: Settings) -> str:
        if cls.key_setting is None:
            return ""
        value = getattr(settings, cls.key_setting, "")
        return value.get_secret_value() if hasattr(value, "get_secret_value") else str(value or "")

    async def list_models(self) -> list[ProviderModel]:
        return []

    @abstractmethod
    async def complete(self, request: AIRequest) -> AIResponse: ...

    async def close(self) -> None:
        return None


ai_providers: Registry[type[AIProvider]] = Registry("AI provider")
