from typing import Protocol

from app.modules.billing.models import PlanView, SubscriptionView


class BillingPort(Protocol):
    async def subscription(self, user_id: str) -> SubscriptionView: ...

    async def pending_count(self) -> int: ...


__all__ = ["BillingPort", "PlanView", "SubscriptionView"]
