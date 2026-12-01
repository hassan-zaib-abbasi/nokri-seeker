from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request
from limits import RateLimitItem, parse
from limits.storage import storage_from_string
from limits.strategies import MovingWindowRateLimiter

from app.core.config import Settings
from app.core.container import Container
from app.core.errors import RateLimitedError


class RateLimiter:
    def __init__(self, storage_uri: str, enabled: bool) -> None:
        self._limiter = MovingWindowRateLimiter(storage_from_string(storage_uri))
        self._enabled = enabled
        self._parsed: dict[str, RateLimitItem] = {}

    def _item(self, rule: str) -> RateLimitItem:
        if rule not in self._parsed:
            self._parsed[rule] = parse(rule)
        return self._parsed[rule]

    def hit(self, rule: str, scope: str, identity: str) -> None:
        if not self._enabled:
            return
        item = self._item(rule)
        if not self._limiter.hit(item, scope, identity):
            reset_at = self._limiter.get_window_stats(item, scope, identity).reset_time
            raise RateLimitedError(
                "Too many requests, please slow down", details={"retry_at_epoch": int(reset_at)}
            )


def _client_identity(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit(
    setting_name: str, key: Callable[[Request], str] = _client_identity
) -> Callable[[Request], Coroutine[Any, Any, None]]:
    """Dependency that applies the limit named by a Settings field, e.g. "RATE_LIMIT_AUTH_LOGIN"."""

    async def dependency(request: Request) -> None:
        container: Container = request.app.state.container
        rule = getattr(container.resolve(Settings), setting_name)
        container.resolve(RateLimiter).hit(rule, setting_name, key(request))

    return dependency
