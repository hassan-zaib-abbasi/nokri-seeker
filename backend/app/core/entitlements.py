"""What a user's plan allows. Billing implements the port; without it, everything is allowed."""

from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from typing import Any, Protocol

from fastapi import Request, status

from app.core.auth import CurrentPrincipal, Principal
from app.core.container import Container
from app.core.errors import AppError


@dataclass(frozen=True)
class TokenLimits:
    daily_tokens: int | None = None
    monthly_tokens: int | None = None
    daily_cost_usd: float | None = None
    monthly_cost_usd: float | None = None


@dataclass(frozen=True)
class Entitlements:
    features: frozenset[str] = field(default_factory=frozenset)
    unrestricted: bool = False
    plan_key: str | None = None
    plan_name: str | None = None
    limits: TokenLimits | None = None
    """None means: use the platform default quota."""

    def has(self, feature: str) -> bool:
        return self.unrestricted or feature in self.features


UNRESTRICTED = Entitlements(unrestricted=True)


class EntitlementsPort(Protocol):
    async def for_user(self, user_id: str) -> Entitlements: ...


class FeatureNotEnabledError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "feature_not_enabled"


async def entitlements_for(container: Container, user_id: str) -> Entitlements:
    if not container.has(EntitlementsPort):
        return UNRESTRICTED
    port: EntitlementsPort = container.resolve(EntitlementsPort)  # type: ignore[type-abstract]
    return await port.for_user(user_id)


def require_feature(
    *features: str,
) -> Callable[[Request, Principal], Coroutine[Any, Any, Principal]]:
    """Route dependency: passes when the user's plan includes any of the given features."""

    async def checker(request: Request, principal: CurrentPrincipal) -> Principal:
        granted = await entitlements_for(request.app.state.container, principal.user_id)
        if not any(granted.has(f) for f in features):
            raise FeatureNotEnabledError(
                "This feature is not included in your plan", details={"features": list(features)}
            )
        return principal

    return checker
