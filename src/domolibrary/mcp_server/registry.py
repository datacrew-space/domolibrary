"""Introspective auto-registration of domolibrary entry points as MCP tools.

Discovers async **classmethod factories** that take `auth` (the `get_by_id` /
`search`-style entry points) on an entity class and registers each via the
generic factory, tagged by its owning class + tier + classification. Bound
instance methods (which presuppose a fetched entity) are excluded — they don't
fit the `(auth, **params)` mold and are surfaced via workflows instead.

The manifest is metadata-only: per-callable `{exclude, name, tier, classification, not_implemented}`.
`not_implemented` tags a stub so the generated docs table shows it as such.
"""

from __future__ import annotations

import inspect
from typing import Any

from mcp.types import ToolAnnotations

from .disclosure import NOT_IMPLEMENTED_TAG
from .factory import AuthResolver, make_tool

# Names never registered as tools regardless of class (aliases / internals).
DEFAULT_DENYLIST = frozenset(
    {
        "from_dict",
        "from_json",
        "get_entity_by_id",
        "dispatch_get_by_id",
        "hydrate_card_metadata",
    }
)


def _annotations_for(classification: str) -> ToolAnnotations:
    if classification == "destructive":
        return ToolAnnotations(destructiveHint=True)
    if classification == "write":
        return ToolAnnotations(readOnlyHint=False)
    return ToolAnnotations(readOnlyHint=True)


def discover_classmethod_tools(cls: type):
    """Yield (name, bound_classmethod) for async classmethods of `cls` taking `auth`."""
    for name, member in inspect.getmembers(cls):
        if name.startswith("_"):
            continue
        # inspect.ismethod is True only for classmethods (bound to the class);
        # instance methods accessed via the class are plain functions.
        if not inspect.ismethod(member):
            continue
        if not inspect.iscoroutinefunction(member):
            continue
        if "auth" not in inspect.signature(member).parameters:
            continue
        yield name, member


def register_entity_class(
    mcp: Any,
    cls: type,
    auth_resolver: AuthResolver,
    *,
    tag: str,
    manifest: dict[str, dict] | None = None,
    default_tier: str = "secondary",
    denylist: frozenset[str] = DEFAULT_DENYLIST,
) -> list[Any]:
    """Auto-register an entity class's classmethod factories. Returns the Tools."""
    manifest = manifest or {}
    registered: list[Any] = []
    for name, member in discover_classmethod_tools(cls):
        spec = manifest.get(name, {})
        if name in denylist or spec.get("exclude"):
            continue
        tool_name = spec.get("name", f"{tag}_{name}")
        tags = {tag, spec.get("tier", default_tier)}
        if spec.get("not_implemented"):
            tags.add(NOT_IMPLEMENTED_TAG)
        annotations = _annotations_for(spec.get("classification", "read"))
        tool = make_tool(
            member,
            auth_resolver,
            name=tool_name,
            tags=tags,
            annotations=annotations,
        )
        mcp.add_tool(tool)
        registered.append(tool)
    return registered
