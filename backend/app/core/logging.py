import logging
import sys
from collections.abc import Iterable, MutableMapping
from typing import Any

import structlog

REDACTED = "***"


def _redactor(keys: Iterable[str]) -> structlog.types.Processor:
    sensitive = {key.lower() for key in keys}

    def redact(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                k: REDACTED if str(k).lower() in sensitive else redact(v) for k, v in value.items()
            }
        if isinstance(value, list):
            return [redact(item) for item in value]
        return value

    def processor(
        _: Any, __: str, event_dict: MutableMapping[str, Any]
    ) -> MutableMapping[str, Any]:
        for key in list(event_dict):
            if key.lower() in sensitive:
                event_dict[key] = REDACTED
            else:
                event_dict[key] = redact(event_dict[key])
        return event_dict

    return processor


def configure_logging(level: str, fmt: str, redact_keys: Iterable[str]) -> None:
    renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer() if fmt == "json" else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redactor(redact_keys),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level.upper())),
        logger_factory=structlog.PrintLoggerFactory(sys.stdout),
        cache_logger_on_first_use=True,
    )
    logging.basicConfig(level=level.upper(), stream=sys.stdout, format="%(message)s")


def get_logger(name: str) -> Any:
    return structlog.get_logger(name)
