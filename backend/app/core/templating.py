from typing import Any

from jinja2 import StrictUndefined, TemplateError
from jinja2.sandbox import SandboxedEnvironment

_html_env = SandboxedEnvironment(autoescape=True, undefined=StrictUndefined, trim_blocks=True)
_text_env = SandboxedEnvironment(autoescape=False, undefined=StrictUndefined, trim_blocks=True)


class TemplateRenderError(Exception):
    pass


def render_html(body: str, context: dict[str, Any]) -> str:
    try:
        return _html_env.from_string(body).render(**context)
    except TemplateError as exc:
        raise TemplateRenderError(f"Template error: {exc}") from exc


def render_text(body: str, context: dict[str, Any]) -> str:
    try:
        return _text_env.from_string(body).render(**context)
    except TemplateError as exc:
        raise TemplateRenderError(f"Template error: {exc}") from exc


def validate_syntax(body: str) -> None:
    try:
        _text_env.parse(body)
    except TemplateError as exc:
        raise TemplateRenderError(f"Template syntax error: {exc}") from exc
