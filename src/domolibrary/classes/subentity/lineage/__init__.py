"""Lineage package for Domo entity dependency tracking.

This package provides lineage handling for tracking dependencies between
Domo entities (datasets, cards, pages, dataflows, publications, etc.).

Modules:
    base: Core DomoLineage class (fields, properties, get(), get_datacenter_lineage)
    registry: Decorators, registries, and import maps for lineage type registration
    federation: Federation connection mixin (subscriber→publisher linking)
    publish_lineage: Publish lineage mixin (subscription/publication chain tracing)
    column_lineage: Column-level lineage mixin (get_column_lineage, to_erd)
    lineage_link: Link registry and handlers
    federation_context: Federation/publish support
    publish_resolver: Subscription resolution utilities
    protocols: Structural types to avoid circular imports

Note:
    Entity-specific lineage handlers and lineage link classes live alongside
    their entities (e.g., classes/DomoCard/lineage.py). They are imported here
    only for registration side effects.
"""

from __future__ import annotations

# Import lineage_link module for direct access
from . import lineage_link

# Base class and registry - import first to avoid circular imports
from .base import (
    DomoLineage,
    FederatedLineageAuthRequiredError,
    PublisherResolution,
    get_lineage_type,
    register_lineage,
    register_lineage_type,
)
from .federation_context import FederationContext
from .lineage_link import (
    DomoLineage_Link,
    _get_lineage_link_class,
    _map_entity_type,
    register_lineage_link,
)
from .publish_resolver import PublishResolver

__all__ = [
    # Base class and registry
    "DomoLineage",
    # Lineage link utilities
    "DomoLineage_Link",
    "FederatedLineageAuthRequiredError",
    # Federation/publish support
    "FederationContext",
    "LineageEdge",
    # Graph classes (lazy load to avoid circular imports)
    "LineageGraph",
    "LineageNode",
    "PublishResolver",
    "PublisherResolution",
    "_get_lineage_link_class",
    "_map_entity_type",
    "get_lineage_type",
    "lineage_link",
    "register_lineage",
    "register_lineage_link",
    "register_lineage_type",
]


def __getattr__(name: str):
    """Lazy load graph classes and trigger registration side effects."""
    # Graph classes
    if name in ("LineageGraph", "LineageNode", "LineageEdge"):
        from ....integrations.graphs.graph import (
            LineageEdge,
            LineageGraph,
            LineageNode,
        )

        # Cache the imports
        globals()["LineageGraph"] = LineageGraph
        globals()["LineageNode"] = LineageNode
        globals()["LineageEdge"] = LineageEdge

        # Import lineage modules for registration side effects
        # Do this only once when graph classes are first accessed
        if not globals().get("_lineage_registered", False):
            from ...DomoAppStudio import lineage as _appstudio_lineage  # noqa: F401
            from ...DomoCard import lineage as _card_lineage  # noqa: F401
            from ...DomoDataflow import lineage as _dataflow_lineage  # noqa: F401
            from ...DomoDataset import lineage as _dataset_lineage  # noqa: F401
            from ...DomoEverywhere import lineage as _everywhere_lineage  # noqa: F401
            from ...DomoPage import lineage as _page_lineage  # noqa: F401
            from ...DomoSandbox import lineage as _sandbox_lineage  # noqa: F401

            globals()["_lineage_registered"] = True

        return globals()[name]

    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
