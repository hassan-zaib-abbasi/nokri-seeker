from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.clock import utcnow
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class Event:
    name: str
    payload: dict[str, Any]
    occurred_at: datetime = field(default_factory=utcnow)


Handler = Callable[[Event], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, name: str, handler: Handler) -> None:
        self._handlers[name].append(handler)

    async def publish(self, name: str, **payload: Any) -> None:
        event = Event(name=name, payload=payload)
        for handler in self._handlers.get(name, []):
            try:
                await handler(event)
            except Exception:
                logger.exception("event_handler_failed", event_name=name, handler=handler.__name__)
