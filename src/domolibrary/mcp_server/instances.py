"""Deterministic Domo instance resolution for the MCP server.

An instance name from a tool call is resolved against a registry by exact
slug, alias, then display-name (case-folded). No fuzzy matching: an unknown or
ambiguous name raises a structured error listing the candidates so the agent
can re-prompt rather than act on the wrong Domo instance.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field


@dataclass
class DomoInstance:
    slug: str
    display_name: str | None = None
    aliases: list[str] = field(default_factory=list)
    bearer_token: str | None = field(default=None, repr=False)


class InstanceResolutionError(Exception):
    """Raised when an instance name matches zero or multiple registry entries."""

    def __init__(self, name: str, candidates: list[dict]):
        self.name = name
        self.candidates = candidates
        super().__init__(
            f"Could not resolve Domo instance {name!r}. "
            f"Candidates: {[c['slug'] for c in candidates]}"
        )


def _catalog(registry: list[DomoInstance]) -> list[dict]:
    return [
        {"slug": i.slug, "display_name": i.display_name, "aliases": list(i.aliases)}
        for i in registry
    ]


def resolve_instance(name: str, registry: list[DomoInstance]) -> DomoInstance:
    """Resolve `name` to exactly one registry entry (slug > alias > display-name)."""
    needle = name.casefold()
    matches = [
        i
        for i in registry
        if needle == i.slug.casefold()
        or needle in {a.casefold() for a in i.aliases}
        or (i.display_name and needle == i.display_name.casefold())
    ]
    if len(matches) == 1:
        return matches[0]
    raise InstanceResolutionError(name, _catalog(registry))


def list_my_domo_instances(registry: list[DomoInstance]) -> list[dict]:
    """Discovery catalog: slug/display_name/aliases only (never tokens)."""
    return _catalog(registry)


def load_env_registry() -> list[DomoInstance]:
    """Single-instance registry from DOMO_INSTANCE (standalone mode).

    Optionally DOMO_INSTANCES may hold a JSON array of
    {slug, display_name, aliases} for multi-instance standalone use.
    """
    raw = os.environ.get("DOMO_INSTANCES")
    if raw:
        return [
            DomoInstance(
                slug=e["slug"],
                display_name=e.get("display_name"),
                aliases=e.get("aliases", []),
            )
            for e in json.loads(raw)
        ]
    slug = os.environ.get("DOMO_INSTANCE")
    return [DomoInstance(slug=slug)] if slug else []
