from typing import Any, Protocol

from app.core.registry import Registry


class ActivityContributor(Protocol):
    """Lets any module add a section to the admin's per-user activity summary."""

    async def summarize(self, user_id: str) -> dict[str, Any]: ...


activity_contributors: Registry[type[ActivityContributor]] = Registry("activity contributor")
