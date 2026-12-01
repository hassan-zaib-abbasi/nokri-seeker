from app.core.config import Settings
from app.core.container import Container
from app.core.db import MongoConnection
from app.core.entitlements import entitlements_for
from app.core.modules import ModuleManifest, ScheduledJob
from app.modules.ai_usage.admin_router import admin_router
from app.modules.ai_usage.models import QuotaLimits
from app.modules.ai_usage.permissions import PERMISSIONS
from app.modules.ai_usage.public import AIUsagePort
from app.modules.ai_usage.repository import (
    PricingRepository,
    QuotasRepository,
    UsageLogsRepository,
    ensure_indexes,
)
from app.modules.ai_usage.router import router
from app.modules.ai_usage.service import UsageService


def _default_limits(s: Settings) -> QuotaLimits:
    return QuotaLimits(
        daily_tokens=s.AI_QUOTA_DEFAULT_DAILY_TOKENS or None,
        monthly_tokens=s.AI_QUOTA_DEFAULT_MONTHLY_TOKENS or None,
        daily_cost_usd=s.AI_QUOTA_DEFAULT_DAILY_COST_USD or None,
        monthly_cost_usd=s.AI_QUOTA_DEFAULT_MONTHLY_COST_USD or None,
        warn_ratio=s.AI_QUOTA_WARN_RATIO,
    )


def register(container: Container) -> None:
    def build(c: Container) -> UsageService:
        s = c.resolve(Settings)
        db = c.resolve(MongoConnection).db
        return UsageService(
            logs=UsageLogsRepository(db),
            pricing=PricingRepository(db),
            quotas=QuotasRepository(db),
            timezone=s.APP_TIMEZONE,
            log_payloads=s.AI_LOG_PAYLOADS,
            default_limits=_default_limits(s),
            seed_dir=s.SEED_DIR,
            rollup_lookback_days=s.AI_USAGE_ROLLUP_LOOKBACK_DAYS,
            entitlements=lambda user_id: entitlements_for(c, user_id),
        )

    container.register(UsageService, build)
    container.register(AIUsagePort, lambda c: c.resolve(UsageService))  # type: ignore[type-abstract]


async def on_startup(container: Container) -> None:
    s = container.resolve(Settings)
    await ensure_indexes(
        container.resolve(MongoConnection).db,
        s.AI_USAGE_LOG_RETENTION_DAYS,
        s.AI_PAYLOAD_RETENTION_DAYS,
    )
    await container.resolve(UsageService).seed()


async def rollup(container: Container) -> None:
    await container.resolve(UsageService).rollup()


manifest = ModuleManifest(
    name="ai_usage",
    depends_on=["users", "documents"],
    routers=[router],
    admin_routers=[admin_router],
    permissions=PERMISSIONS,
    register=register,
    on_startup=on_startup,
    scheduled_jobs=[ScheduledJob("ai_usage.rollup", "AI_USAGE_ROLLUP_INTERVAL_MINUTES", rollup)],
)
