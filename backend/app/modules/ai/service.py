import hashlib
import json
import time
import uuid
from datetime import timedelta
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.logging import get_logger
from app.modules.ai.config_service import AIConfigService
from app.modules.ai.credentials import CredentialsService
from app.modules.ai.providers.base import (
    AIProvider,
    AIProviderError,
    AIRefusalError,
    AIRequest,
    AIResponse,
    AISchemaTooLargeError,
    SystemBlock,
    TokenUsage,
    ai_providers,
)
from app.modules.ai.public import AIOutputInvalidError, AIResult, AITurn
from app.modules.ai.repository import AICacheRepository
from app.modules.ai.schema import (
    extract_json,
    schema_instruction,
    strict_json_schema,
    union_count,
)
from app.modules.ai_usage.public import (
    AIFeatureDisabledError,
    AIUsagePort,
    UsageRecord,
    UsageStatus,
)

T = TypeVar("T", bound=BaseModel)
logger = get_logger(__name__)

RETRY_INSTRUCTION = (
    "Your previous answer did not match the required JSON schema. Validation errors:\n{errors}\n"
    "Return only the corrected JSON object."
)


class AIService:
    """The only path to AI providers: routing, quotas, caching, validation and usage logging."""

    def __init__(
        self,
        config: AIConfigService,
        usage: AIUsagePort,
        cache: AICacheRepository,
        settings: Settings,
        credentials: CredentialsService,
    ) -> None:
        self._config = config
        self._usage = usage
        self._cache = cache
        self._settings = settings
        self._credentials = credentials
        self._providers: dict[str, tuple[str | None, AIProvider]] = {}

    async def provider(self, name: str) -> AIProvider:
        """Rebuilt when the stored key changes, so admin updates reach every process."""
        key = await self._credentials.api_key(name)
        cached = self._providers.get(name)
        if cached and cached[0] == key:
            return cached[1]
        if cached:
            await cached[1].close()
        provider = ai_providers.get(name).from_settings(self._settings, api_key=key)
        self._providers[name] = (key, provider)
        return provider

    async def close(self) -> None:
        for _, provider in self._providers.values():
            await provider.close()
        self._providers.clear()

    def _cache_key(
        self, feature: str, prompt_version: int, model: str, parts: dict[str, Any]
    ) -> str:
        raw = json.dumps(
            {"feature": feature, "prompt": prompt_version, "model": model, "parts": parts},
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(raw.encode()).hexdigest()

    async def _record(
        self,
        *,
        request_id: str,
        user_id: str | None,
        feature: str,
        provider: str,
        model: str,
        status: UsageStatus,
        usage: TokenUsage,
        latency_ms: float,
        error: str | None = None,
        prompt: str | None = None,
        response: str | None = None,
    ) -> float:
        return await self._usage.record(
            UsageRecord(
                request_id=request_id,
                user_id=user_id,
                feature=feature,
                provider=provider,
                model=model,
                status=status,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                cache_write_tokens=usage.cache_write_tokens,
                cache_read_tokens=usage.cache_read_tokens,
                latency_ms=latency_ms,
                error=error,
                prompt=prompt,
                response=response,
            )
        )

    async def _record_failure(
        self,
        exc: AIProviderError,
        route: Any,
        request_id: str,
        user_id: str | None,
        feature: str,
        started: float,
        prompt: str,
    ) -> None:
        status = UsageStatus.REFUSED if isinstance(exc, AIRefusalError) else UsageStatus.ERROR
        await self._record(
            request_id=request_id,
            user_id=user_id,
            feature=feature,
            provider=route.provider,
            model=route.model,
            status=status,
            usage=exc.usage,
            latency_ms=(time.perf_counter() - started) * 1000,
            error=exc.message,
            prompt=prompt,
        )

    async def _complete_or_record(
        self,
        provider: AIProvider,
        route: Any,
        system: list[SystemBlock],
        messages: list[dict[str, Any]],
        request_id: str,
        user_id: str | None,
        feature: str,
        prompt: str,
    ) -> AIResponse:
        started = time.perf_counter()
        try:
            return await provider.complete(
                AIRequest(
                    model=route.model,
                    system=system,
                    messages=messages,
                    max_tokens=route.max_tokens,
                    effort=route.effort,
                    json_schema=None,
                    fallbacks=route.fallbacks,
                )
            )
        except AIProviderError as exc:
            await self._record_failure(exc, route, request_id, user_id, feature, started, prompt)
            raise

    async def converse(
        self,
        *,
        feature: str,
        user_id: str | None,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        model: str | None = None,
        effort: str | None = None,
    ) -> AITurn:
        """One turn of a tool-using conversation: routing, quota and usage logging as `run`.

        `model` and `effort` override the route (per-user preferences); the caller only passes
        models from the configured tiers.
        """
        route = await self._config.route(feature)
        if model or effort:
            route = route.model_copy(
                update={"model": model or route.model, "effort": effort or route.effort}
            )
        if not route.enabled:
            raise AIFeatureDisabledError(
                "This AI feature is turned off", details={"feature": feature}
            )
        quota = await self._usage.check(user_id, feature)
        provider = await self.provider(route.provider)
        request_id = uuid.uuid4().hex
        last_user = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
        prompt_log = last_user if isinstance(last_user, str) else json.dumps(last_user)[:4000]
        started = time.perf_counter()
        try:
            response = await provider.complete(
                AIRequest(
                    model=route.model,
                    system=[SystemBlock(system, cache=True)],
                    messages=messages,
                    max_tokens=route.max_tokens,
                    effort=route.effort,
                    fallbacks=route.fallbacks,
                    tools=tools,
                )
            )
        except AIProviderError as exc:
            await self._record_failure(
                exc, route, request_id, user_id, feature, started, prompt_log
            )
            raise
        cost = await self._record(
            request_id=request_id,
            user_id=user_id,
            feature=feature,
            provider=route.provider,
            model=response.model,
            status=UsageStatus.SUCCESS,
            usage=response.usage,
            latency_ms=(time.perf_counter() - started) * 1000,
            prompt=prompt_log,
            response=response.text,
        )
        return AITurn(
            content=response.content,
            text=response.text,
            stop_reason=response.stop_reason,
            model=response.model,
            cost_usd=cost,
            quota_warning=quota.warning,
        )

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
    ) -> AIResult[T]:
        route = await self._config.route(feature)
        if not route.enabled:
            raise AIFeatureDisabledError(
                "This AI feature is turned off", details={"feature": feature}
            )
        quota = await self._usage.check(user_id, feature)
        prompt = await self._config.render(prompt_key, variables)
        request_id = uuid.uuid4().hex

        key = None
        if cache_key is not None and self._settings.AI_CACHE_TTL_HOURS > 0:
            key = self._cache_key(feature, prompt.version, route.model, cache_key)
            hit = await self._cache.get(key)
            if hit:
                await self._record(
                    request_id=request_id,
                    user_id=user_id,
                    feature=feature,
                    provider=route.provider,
                    model=route.model,
                    status=UsageStatus.CACHE_HIT,
                    usage=TokenUsage(),
                    latency_ms=0,
                )
                payload = hit["payload"]
                cached_data = (
                    output.model_validate(payload["data"])
                    if output and payload.get("data")
                    else None
                )
                return AIResult(cached_data, payload["text"], route.model, True, 0.0, quota.warning)

        system = [SystemBlock(prompt.system)]
        if cached_context:
            system.append(SystemBlock(cached_context, cache=True))
        messages: list[dict[str, Any]] = [{"role": "user", "content": prompt.user}]
        schema = strict_json_schema(output) if output else None
        if schema and union_count(schema) > self._settings.AI_SCHEMA_MAX_UNION_PARAMS:
            system = [*system, SystemBlock(schema_instruction(schema))]
            schema = None
        attempts = self._settings.AI_STRUCTURED_MAX_ATTEMPTS if output else 1
        provider = await self.provider(route.provider)
        total_cost = 0.0

        for attempt in range(1, attempts + 1):
            started = time.perf_counter()
            try:
                response: AIResponse = await provider.complete(
                    AIRequest(
                        model=route.model,
                        system=system,
                        messages=messages,
                        max_tokens=route.max_tokens,
                        effort=route.effort,
                        json_schema=schema,
                        fallbacks=route.fallbacks,
                    )
                )
            except AISchemaTooLargeError:
                if schema is None:
                    raise
                logger.info("ai_schema_prompt_mode", feature=feature)
                system = [*system, SystemBlock(schema_instruction(schema))]
                schema = None
                response = await self._complete_or_record(
                    provider, route, system, messages, request_id, user_id, feature, prompt.user
                )
            except AIProviderError as exc:
                await self._record_failure(
                    exc, route, request_id, user_id, feature, started, prompt.user
                )
                raise
            latency = (time.perf_counter() - started) * 1000
            data: T | None = None
            failure: str | None = None
            if output is not None:
                try:
                    data = output.model_validate_json(extract_json(response.text))
                except ValidationError as exc:
                    failure = exc.json(include_url=False)
            total_cost += await self._record(
                request_id=request_id,
                user_id=user_id,
                feature=feature,
                provider=route.provider,
                model=response.model,
                status=UsageStatus.ERROR if failure else UsageStatus.SUCCESS,
                usage=response.usage,
                latency_ms=latency,
                error="invalid structured output" if failure else None,
                prompt=prompt.user,
                response=response.text,
            )
            if failure is None:
                if key:
                    await self._cache.put(
                        key,
                        feature,
                        {
                            "text": response.text,
                            "data": data.model_dump(mode="json") if data else None,
                        },
                        utcnow() + timedelta(hours=self._settings.AI_CACHE_TTL_HOURS),
                    )
                return AIResult(
                    data, response.text, response.model, False, total_cost, quota.warning
                )
            logger.warning("ai_invalid_output", feature=feature, attempt=attempt)
            messages = [
                *messages,
                {"role": "assistant", "content": response.text},
                {"role": "user", "content": RETRY_INSTRUCTION.format(errors=failure)},
            ]
        raise AIOutputInvalidError("The AI returned an invalid response. Please try again.")
