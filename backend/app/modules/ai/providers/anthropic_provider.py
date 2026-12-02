from typing import Any

import anthropic

from app.core.config import Settings
from app.modules.ai.providers.base import (
    AINotConfiguredError,
    AIProvider,
    AIProviderError,
    AIRefusalError,
    AIRequest,
    AIResponse,
    AISchemaTooLargeError,
    ProviderModel,
    TokenUsage,
    ai_providers,
)


def _usage(raw: Any) -> TokenUsage:
    return TokenUsage(
        input_tokens=raw.input_tokens or 0,
        output_tokens=raw.output_tokens or 0,
        cache_write_tokens=getattr(raw, "cache_creation_input_tokens", None) or 0,
        cache_read_tokens=getattr(raw, "cache_read_input_tokens", None) or 0,
    )


@ai_providers.register("anthropic")
class AnthropicProvider(AIProvider):
    name = "anthropic"
    key_setting = "ANTHROPIC_API_KEY"

    def __init__(self, api_key: str, timeout: float, max_retries: int, fallback_beta: str) -> None:
        self._client = (
            anthropic.AsyncAnthropic(api_key=api_key, timeout=timeout, max_retries=max_retries)
            if api_key
            else None
        )
        self._fallback_beta = fallback_beta

    @classmethod
    def from_settings(cls, settings: Settings, api_key: str | None = None) -> "AnthropicProvider":
        return cls(
            api_key=api_key or cls.env_api_key(settings),
            timeout=settings.ANTHROPIC_TIMEOUT_SECONDS,
            max_retries=settings.ANTHROPIC_MAX_RETRIES,
            fallback_beta=settings.AI_REFUSAL_FALLBACK_BETA,
        )

    async def list_models(self) -> list[ProviderModel]:
        if self._client is None:
            raise AINotConfiguredError("No Anthropic API key is configured")
        try:
            page = await self._client.models.list(limit=100)
        except anthropic.AuthenticationError as exc:
            raise AIProviderError("Anthropic rejected the API key", code="ai_key_invalid") from exc
        except anthropic.APIError as exc:
            raise AIProviderError(f"Could not reach Anthropic: {exc}") from exc
        return [ProviderModel(id=m.id, display_name=m.display_name) for m in page.data]

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()

    def _params(self, request: AIRequest) -> dict[str, Any]:
        system = [
            {
                "type": "text",
                "text": block.text,
                **({"cache_control": {"type": "ephemeral"}} if block.cache else {}),
            }
            for block in request.system
        ]
        output_config: dict[str, Any] = {}
        if request.effort:
            output_config["effort"] = request.effort
        if request.json_schema:
            output_config["format"] = {"type": "json_schema", "schema": request.json_schema}
        params: dict[str, Any] = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "system": system,
            "messages": request.messages,
        }
        if output_config:
            params["output_config"] = output_config
        if request.tools:
            params["tools"] = request.tools
            # Agent loops resend a growing prefix: cache up to the last block automatically.
            params["cache_control"] = {"type": "ephemeral"}
        return params

    async def complete(self, request: AIRequest) -> AIResponse:
        if self._client is None:
            raise AINotConfiguredError(
                "No Anthropic API key: add one in Admin > AI config > API keys"
            )
        params = self._params(request)
        try:
            if request.fallbacks:
                message: Any = await self._client.beta.messages.create(
                    **params, betas=[self._fallback_beta], fallbacks="default"
                )
            else:
                message = await self._client.messages.create(**params)
        except anthropic.AuthenticationError as exc:
            raise AINotConfiguredError("The Anthropic API key was rejected") from exc
        except anthropic.BadRequestError as exc:
            message = str(exc.message)
            if "grammar is too large" in message or "too many parameters with union" in message:
                raise AISchemaTooLargeError("Structured output schema too large") from exc
            raise AIProviderError(
                f"AI provider rejected the request: {exc.message}",
                details={"status": exc.status_code},
            ) from exc
        except anthropic.RateLimitError as exc:
            raise AIProviderError(
                "The AI provider is rate limiting requests; try again shortly",
                code="ai_rate_limited",
            ) from exc
        except anthropic.APIStatusError as exc:
            raise AIProviderError(
                f"AI provider error ({exc.status_code})", details={"status": exc.status_code}
            ) from exc
        except anthropic.APIConnectionError as exc:
            raise AIProviderError("Cannot reach the AI provider", code="ai_unreachable") from exc

        usage = _usage(message.usage)
        if message.stop_reason == "refusal":
            category = getattr(getattr(message, "stop_details", None), "category", None)
            raise AIRefusalError(
                "The AI declined this request", usage=usage, details={"category": category}
            )
        text = "".join(block.text for block in message.content if block.type == "text")
        return AIResponse(
            text=text,
            model=message.model,
            stop_reason=message.stop_reason,
            usage=usage,
            request_id=getattr(message, "_request_id", None),
            content=[block.to_dict() for block in message.content] if request.tools else [],
        )
