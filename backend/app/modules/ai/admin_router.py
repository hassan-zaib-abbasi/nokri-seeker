from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.core.auth import CurrentPrincipal, Principal, require_permissions
from app.core.container import provide
from app.modules.ai.config_service import AIConfigService, PromptInput
from app.modules.ai.credentials import CredentialsService, CredentialView
from app.modules.ai.models import RouteSettings
from app.modules.ai.permissions import AI_CONFIGURE
from app.modules.ai.providers.base import AIProviderError
from app.modules.ai.public import AIResult
from app.modules.ai.service import AIService
from app.modules.audit.public import AuditPort, AuditRecord

admin_router = APIRouter(
    prefix="/ai", tags=["admin: ai"], dependencies=[Depends(require_permissions(AI_CONFIGURE))]
)

ConfigDep = Annotated[AIConfigService, Depends(provide(AIConfigService))]
AIDep = Annotated[AIService, Depends(provide(AIService))]


class RouteView(BaseModel):
    feature: str
    description: str
    tier: str
    settings: RouteSettings
    updated_at: datetime


class PromptView(BaseModel):
    key: str
    version: int
    active: bool
    description: str
    system: str
    user: str
    created_at: datetime


class TestRequest(BaseModel):
    message: str = Field(default="Reply with one short friendly sentence.", max_length=500)


class TestResult(BaseModel):
    model: str
    text: str
    cost_usd: float


@admin_router.get("/providers", response_model=list[str])
async def list_providers(config: ConfigDep) -> list[str]:
    return config.providers()


@admin_router.get("/routes", response_model=list[RouteView])
async def list_routes(config: ConfigDep) -> list[RouteView]:
    return [RouteView.model_validate(r, from_attributes=True) for r in await config.list_routes()]


@admin_router.put("/routes/{feature}", response_model=RouteView)
async def update_route(feature: str, body: RouteSettings, config: ConfigDep) -> RouteView:
    return RouteView.model_validate(await config.update_route(feature, body), from_attributes=True)


@admin_router.get("/prompts", response_model=list[PromptView])
async def list_prompts(config: ConfigDep) -> list[PromptView]:
    return [PromptView.model_validate(p, from_attributes=True) for p in await config.list_prompts()]


@admin_router.get("/prompts/{key}/versions", response_model=list[PromptView])
async def prompt_versions(key: str, config: ConfigDep) -> list[PromptView]:
    return [
        PromptView.model_validate(p, from_attributes=True)
        for p in await config.prompt_versions(key)
    ]


@admin_router.post("/prompts/{key}", response_model=PromptView, status_code=201)
async def save_prompt(key: str, body: PromptInput, config: ConfigDep) -> PromptView:
    return PromptView.model_validate(await config.save_prompt(key, body), from_attributes=True)


@admin_router.post("/prompts/{key}/versions/{version}/activate", response_model=PromptView)
async def activate_prompt(key: str, version: int, config: ConfigDep) -> PromptView:
    return PromptView.model_validate(
        await config.activate_prompt(key, version), from_attributes=True
    )


@admin_router.post("/test", response_model=TestResult)
async def test_connection(body: TestRequest, principal: CurrentPrincipal, ai: AIDep) -> TestResult:
    result: AIResult[BaseModel] = await ai.run(
        feature="admin_test",
        user_id=principal.user_id,
        prompt_key="admin_test",
        variables={"message": body.message},
    )
    return TestResult(model=result.model, text=result.text, cost_usd=result.cost_usd)


CredentialsDep = Annotated[CredentialsService, Depends(provide(CredentialsService))]
AuditDep = Annotated[AuditPort, Depends(provide(AuditPort))]


class KeyInput(BaseModel):
    api_key: str = Field(min_length=8, max_length=500)


class ModelView(BaseModel):
    id: str
    display_name: str


class KeyTestResult(BaseModel):
    ok: bool
    models: int
    error: str | None = None


async def _audit(
    audit: AuditPort, principal: Principal, request: Request, action: str, provider: str
) -> None:
    await audit.record(
        AuditRecord(
            actor_id=principal.user_id,
            actor_email=principal.email,
            action=action,
            target_type="ai_provider",
            target_id=provider,
            ip=request.client.host if request.client else None,
        )
    )


@admin_router.get("/credentials", response_model=list[CredentialView])
async def list_credentials(credentials: CredentialsDep) -> list[CredentialView]:
    return await credentials.list_views()


@admin_router.put("/credentials/{provider}", response_model=CredentialView)
async def save_credential(
    provider: str,
    body: KeyInput,
    request: Request,
    principal: CurrentPrincipal,
    credentials: CredentialsDep,
    audit: AuditDep,
) -> CredentialView:
    view = await credentials.save(provider, body.api_key, principal.email)
    await _audit(audit, principal, request, "ai.api_key_updated", provider)
    return view


@admin_router.delete("/credentials/{provider}", response_model=CredentialView)
async def delete_credential(
    provider: str,
    request: Request,
    principal: CurrentPrincipal,
    credentials: CredentialsDep,
    audit: AuditDep,
) -> CredentialView:
    view = await credentials.delete(provider)
    await _audit(audit, principal, request, "ai.api_key_removed", provider)
    return view


@admin_router.post("/credentials/{provider}/test", response_model=KeyTestResult)
async def test_credential(provider: str, ai: AIDep, credentials: CredentialsDep) -> KeyTestResult:
    await credentials.view(provider)
    try:
        models = await (await ai.provider(provider)).list_models()
    except AIProviderError as exc:
        return KeyTestResult(ok=False, models=0, error=exc.message)
    return KeyTestResult(ok=True, models=len(models))


@admin_router.get("/providers/{provider}/models", response_model=list[ModelView])
async def list_models(provider: str, ai: AIDep, credentials: CredentialsDep) -> list[ModelView]:
    await credentials.view(provider)
    try:
        models = await (await ai.provider(provider)).list_models()
    except AIProviderError:
        return []
    return [ModelView(id=m.id, display_name=m.display_name) for m in models]
