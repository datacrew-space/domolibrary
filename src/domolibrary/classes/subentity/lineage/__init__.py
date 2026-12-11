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
from .graph import LineageEdge, LineageGraph, LineageNode
from .lineage_link import (
    DomoLineage_Link,
    _get_lineage_link_class,
    _map_entity_type,
    register_lineage_link,
)
from .publish_resolver import PublishResolver
from .registry import _LINEAGE_IMPORT_MAP

__all__ = [
    "_LINEAGE_IMPORT_MAP",
    # Base class and registry
    "DomoLineage",
    # Lineage link utilities
    "DomoLineage_Link",
    "FederatedLineageAuthRequiredError",
    # Federation/publish support
    "FederationContext",
    "LineageEdge",
    # Graph classes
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
