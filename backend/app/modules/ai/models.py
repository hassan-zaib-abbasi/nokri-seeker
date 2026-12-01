from datetime import datetime

from pydantic import BaseModel, Field

from app.core.repository import MongoModel

EFFORT_PATTERN = r"^(low|medium|high|xhigh|max)$"


class RouteSettings(BaseModel):
    provider: str
    model: str
    max_tokens: int = Field(gt=0)
    effort: str | None = Field(default=None, pattern=EFFORT_PATTERN)
    fallbacks: bool = False
    enabled: bool = True


class ModelRouteDocument(MongoModel):
    feature: str
    description: str
    tier: str
    settings: RouteSettings
    updated_at: datetime


class PromptTemplateDocument(MongoModel):
    key: str
    version: int
    active: bool
    description: str
    system: str
    user: str
    origin: str | None = None
    created_at: datetime
