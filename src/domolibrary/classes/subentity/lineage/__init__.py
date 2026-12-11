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
