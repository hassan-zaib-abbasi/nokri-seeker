import json
import re
from typing import Any

from pydantic import BaseModel

KEPT_KEYWORDS = frozenset(
    {
        "type",
        "properties",
        "required",
        "items",
        "enum",
        "anyOf",
        "description",
        "additionalProperties",
        "const",
    }
)
SIMPLE_TYPES = frozenset({"string", "number", "integer", "boolean"})
FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _resolve(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, list):
        return [_resolve(item, defs) for item in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        target = defs[node["$ref"].rsplit("/", 1)[-1]]
        return _resolve({**target, **{k: v for k, v in node.items() if k != "$ref"}}, defs)
    return {key: _resolve(value, defs) for key, value in node.items()}


def _nullable(variants: list[Any]) -> dict[str, Any] | None:
    """anyOf[X, null] -> X with null allowed, which keeps the compiled grammar small."""
    non_null = [v for v in variants if v.get("type") != "null"]
    if len(variants) != 2 or len(non_null) != 1:
        return None
    inner = dict(non_null[0])
    kind = inner.get("type")
    if isinstance(kind, str) and kind in SIMPLE_TYPES and "enum" not in inner:
        inner["type"] = [kind, "null"]
        return inner
    return None


def _strict(node: Any) -> Any:
    if isinstance(node, list):
        return [_strict(item) for item in node]
    if not isinstance(node, dict):
        return node
    if "anyOf" in node:
        flattened = _nullable([_strict(v) for v in node["anyOf"]])
        if flattened is not None:
            if "description" in node:
                flattened["description"] = node["description"]
            return flattened
    cleaned: dict[str, Any] = {}
    for key, value in node.items():
        if key == "properties":
            cleaned[key] = {name: _strict(schema) for name, schema in value.items()}
        elif key in KEPT_KEYWORDS:
            cleaned[key] = _strict(value)
    if "properties" in cleaned:
        cleaned["required"] = list(cleaned["properties"])
        cleaned["additionalProperties"] = False
    return cleaned


def strict_json_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Self-contained schema: refs inlined, every property required, no extra keys."""
    raw = model.model_json_schema()
    resolved = _resolve({k: v for k, v in raw.items() if k != "$defs"}, raw.get("$defs", {}))
    return dict(_strict(resolved))


def union_count(node: Any) -> int:
    """Parameters the provider counts as unions: nullable type arrays and anyOf branches."""
    if isinstance(node, list):
        return sum(union_count(item) for item in node)
    if not isinstance(node, dict):
        return 0
    own = int(isinstance(node.get("type"), list) or "anyOf" in node)
    return own + sum(union_count(value) for value in node.values())


def schema_instruction(schema: dict[str, Any]) -> str:
    return (
        "Respond with only a single JSON object (no prose, no code fences) that validates "
        f"against this JSON Schema:\n{json.dumps(schema, separators=(',', ':'))}"
    )


def extract_json(text: str) -> str:
    stripped = FENCE.sub("", text.strip()).strip()
    start, end = stripped.find("{"), stripped.rfind("}")
    return stripped[start : end + 1] if start != -1 and end > start else stripped
