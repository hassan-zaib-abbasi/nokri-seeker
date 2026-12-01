import json
from pathlib import Path

from pydantic import BaseModel, TypeAdapter

from app.core.clock import utcnow
from app.core.errors import NotFoundError, ValidationAppError
from app.core.templating import TemplateRenderError, render_text, validate_syntax
from app.modules.ai.models import ModelRouteDocument, PromptTemplateDocument, RouteSettings
from app.modules.ai.providers.base import ai_providers
from app.modules.ai.repository import PromptsRepository, RoutesRepository

ROUTES_SEED_FILE = "ai_routes.json"
PROMPT_INDEX_FILE = "index.json"
PROMPT_ORIGIN_FILE = "file"
PROMPT_ORIGIN_ADMIN = "admin"


class RouteSeed(BaseModel):
    feature: str
    description: str
    tier: str
    max_tokens: int
    effort: str | None
    fallbacks: bool


class PromptSeed(BaseModel):
    key: str
    description: str
    system_file: str
    user_file: str


class PromptInput(BaseModel):
    description: str
    system: str
    user: str


class RenderedPrompt(BaseModel):
    key: str
    version: int
    system: str
    user: str


class AIConfigService:
    def __init__(
        self,
        routes: RoutesRepository,
        prompts: PromptsRepository,
        seed_dir: Path,
        prompts_dir: Path,
        tier_models: dict[str, str],
        default_provider: str,
    ) -> None:
        self._routes = routes
        self._prompts = prompts
        self._seed_dir = seed_dir
        self._prompts_dir = prompts_dir
        self._tier_models = tier_models
        self._default_provider = default_provider

    async def seed(self) -> None:
        routes_file = self._seed_dir / ROUTES_SEED_FILE
        if routes_file.exists():
            for seed in TypeAdapter(list[RouteSeed]).validate_python(
                json.loads(routes_file.read_text("utf-8"))
            ):
                settings = RouteSettings(
                    provider=self._default_provider,
                    model=self._tier_models[seed.tier],
                    max_tokens=seed.max_tokens,
                    effort=seed.effort,
                    fallbacks=seed.fallbacks,
                )
                await self._routes.insert_if_missing(
                    {
                        "feature": seed.feature,
                        "description": seed.description,
                        "tier": seed.tier,
                        "settings": settings.model_dump(),
                        "updated_at": utcnow(),
                    }
                )
        index = self._prompts_dir / PROMPT_INDEX_FILE
        if index.exists():
            for prompt in TypeAdapter(list[PromptSeed]).validate_python(
                json.loads(index.read_text("utf-8"))
            ):
                await self._seed_prompt(prompt)

    async def _seed_prompt(self, prompt: PromptSeed) -> None:
        """New prompts are inserted; file-sourced prompts follow file changes, admin edits win."""
        system = (self._prompts_dir / prompt.system_file).read_text("utf-8")
        user = (self._prompts_dir / prompt.user_file).read_text("utf-8")
        latest = await self._prompts.latest_version(prompt.key)
        active = await self._prompts.active(prompt.key) if latest else None
        if latest:
            from_file = active is not None and (
                active.origin == PROMPT_ORIGIN_FILE
                or (active.origin is None and active.version == 1)
            )
            if not from_file or active is None or (active.system, active.user) == (system, user):
                return
        await self._prompts.insert(
            {
                "key": prompt.key,
                "version": latest + 1,
                "active": False,
                "description": prompt.description,
                "system": system,
                "user": user,
                "origin": PROMPT_ORIGIN_FILE,
                "created_at": utcnow(),
            }
        )
        await self._prompts.activate(prompt.key, latest + 1)

    async def route(self, feature: str) -> RouteSettings:
        route = await self._routes.get(feature)
        if route is None:
            raise NotFoundError(f"No AI route configured for feature '{feature}'")
        return route.settings

    async def list_routes(self) -> list[ModelRouteDocument]:
        return await self._routes.list_all()

    async def update_route(self, feature: str, settings: RouteSettings) -> ModelRouteDocument:
        if settings.provider not in ai_providers.items():
            raise ValidationAppError(
                "Unknown AI provider", details={"available": ai_providers.keys()}
            )
        return await self._routes.update_settings(feature, settings)

    @staticmethod
    def providers() -> list[str]:
        return ai_providers.keys()

    async def render(self, key: str, variables: dict[str, object]) -> RenderedPrompt:
        template = await self._prompts.active(key)
        if template is None:
            raise NotFoundError(f"Prompt template '{key}' not found")
        try:
            return RenderedPrompt(
                key=key,
                version=template.version,
                system=render_text(template.system, variables),
                user=render_text(template.user, variables),
            )
        except TemplateRenderError as exc:
            raise ValidationAppError(str(exc), code="prompt_render_failed") from exc

    async def list_prompts(self) -> list[PromptTemplateDocument]:
        return await self._prompts.list_active()

    async def prompt_versions(self, key: str) -> list[PromptTemplateDocument]:
        versions = await self._prompts.versions(key)
        if not versions:
            raise NotFoundError("Prompt template not found")
        return versions

    async def save_prompt(self, key: str, data: PromptInput) -> PromptTemplateDocument:
        current = await self._prompts.latest_version(key)
        if current == 0:
            raise NotFoundError("Prompt template not found")
        for body in (data.system, data.user):
            try:
                validate_syntax(body)
            except TemplateRenderError as exc:
                raise ValidationAppError(str(exc), code="invalid_template") from exc
        created = await self._prompts.insert(
            {
                "key": key,
                "version": current + 1,
                "active": False,
                **data.model_dump(),
                "origin": PROMPT_ORIGIN_ADMIN,
                "created_at": utcnow(),
            }
        )
        return await self._prompts.activate(key, created.version)

    async def activate_prompt(self, key: str, version: int) -> PromptTemplateDocument:
        return await self._prompts.activate(key, version)
