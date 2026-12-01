from dataclasses import dataclass
from typing import Any, Generic, Protocol, TypeVar

from pydantic import BaseModel

from app.modules.ai.providers.base import AINotConfiguredError, AIProviderError, AIRefusalError

T = TypeVar("T", bound=BaseModel)


class AIOutputInvalidError(AIProviderError):
    code = "ai_invalid_output"


@dataclass(frozen=True)
class AIResult(Generic[T]):
    data: T | None
    text: str
    model: str
    cached: bool
    cost_usd: float
    quota_warning: bool


class AIPort(Protocol):
    async def run(
        self,
        *,
        feature: str,
        user_id: str | None,
        prompt_key: str,
        variables: dict[str, Any],
        output: type[T] | None = None,
        cached_context: str | None = None,
        cache_key: dict[str, Any] | None = None,
    ) -> AIResult[T]: ...


__all__ = [
    "AINotConfiguredError",
    "AIOutputInvalidError",
    "AIPort",
    "AIProviderError",
    "AIRefusalError",
    "AIResult",
]
