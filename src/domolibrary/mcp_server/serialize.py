"""Serialize domolibrary return values into JSON-safe structures for MCP tools."""

from __future__ import annotations

import dataclasses
from typing import Any

from ..base.entities import DomoEntity
from ..client.response import ResponseGetData

_DROP = object()  # sentinel: value is non-serializable and carries no str contract


def _is_json_safe(value: Any) -> bool:
    """True if `value` is a JSON-encodable structure of primitives."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return True
    if isinstance(value, list):
        return all(_is_json_safe(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and _is_json_safe(v) for k, v in value.items())
    return False


def _reduce(obj: Any) -> Any:
    """Structurally reduce `obj` to a JSON-safe value, or `_DROP` if it cannot
    be represented without stringifying (so dataclass fields can be dropped)."""
    if isinstance(obj, ResponseGetData):
        return obj.response
    if hasattr(obj, "to_mcp") and callable(obj.to_mcp):
        return obj.to_mcp()
    if isinstance(obj, DomoEntity):
        return obj.raw
    if isinstance(obj, list):
        return [to_mcp_json(item) for item in obj]
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        out = {}
        for f in dataclasses.fields(obj):
            reduced = _reduce(getattr(obj, f.name))
            if reduced is not _DROP and _is_json_safe(reduced):
                out[f.name] = reduced
        return out
    if _is_json_safe(obj):
        return obj
    return _DROP


def to_mcp_json(obj: Any) -> Any:
    """Convert a domolibrary return value into a JSON-safe Python value.

    Dispatch: ResponseGetData -> .response; objects with to_mcp() -> that;
    DomoEntity -> .raw; list -> element-wise; dataclass -> field dict (dropping
    non-serializable fields like `auth`); otherwise the value if JSON-safe, else str().
    """
    reduced = _reduce(obj)
    return str(obj) if reduced is _DROP else reduced
