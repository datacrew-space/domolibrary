"""Tool-disclosure layer: advertise toolsets by class, reveal tools on demand.

The full domolibrary surface is large, so the default `tools/list` advertises only
the primary tier plus two meta tools:
  - list_domo_capabilities: the catalog of classes/toolsets (not per-tool schemas)
  - reveal_toolset(name): per-session `ctx.enable_components(tags={name})` to
    expose a class's tools for the calling session (fires tools/list_changed).
"""

from __future__ import annotations

from typing import Any

from fastmcp import Context

# Tag on a registered tool whose implementation is a stub; the docs table reads it.
NOT_IMPLEMENTED_TAG = "not_implemented"

# Tags that are not capability classes. "not_implemented" marks a registered stub.
NON_CLASS_TAGS = frozenset(
    {"primary", "secondary", "internal", "meta", NOT_IMPLEMENTED_TAG}
)


def _class_tags(tags: set[str] | None) -> list[str]:
    return [t for t in (tags or set()) if t not in NON_CLASS_TAGS]


def build_capabilities_catalog(tools: list[Any]) -> list[dict]:
    """Group tools by their class tag into an advertisable catalog."""
    by_class: dict[str, list[str]] = {}
    for tool in tools:
        for cls in _class_tags(getattr(tool, "tags", None)):
            by_class.setdefault(cls, []).append(tool.name)
    return [
        {"class": cls, "tool_count": len(names), "tools": sorted(names)}
        for cls, names in sorted(by_class.items())
    ]


def make_list_capabilities(catalog: list[dict]):
    """Build the list_domo_capabilities tool from a captured catalog."""

    async def list_domo_capabilities() -> list[dict]:
        """List Domo capability toolsets (by class). Use reveal_toolset to expand one."""
        return catalog

    return list_domo_capabilities


def make_reveal_toolset(tools: list[Any]):
    """Build the reveal_toolset tool over the full (captured) tool list."""

    async def reveal_toolset(name: str, ctx: Context) -> dict:
        """Reveal a capability toolset's tools for this session, then call them."""
        await ctx.enable_components(tags={name})
        revealed = [
            t.name for t in tools if name in (getattr(t, "tags", None) or set())
        ]
        return {"revealed": revealed}

    return reveal_toolset


def apply_primary_only(mcp: Any) -> None:
    """Restrict the default advertised surface to the primary tier."""
    mcp.enable(tags={"primary"}, only=True)
