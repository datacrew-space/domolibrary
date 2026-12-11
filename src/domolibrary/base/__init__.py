"""
Domo entity system.

This package provides foundational classes for all Domo entities with support
for authentication, relationships, lineage tracking, and entity management.

Modules:
- base: Foundational classes and enhanced enums
- entities: Core Domo entity classes and managers

The design provides a consistent interface across all Domo entity types
while supporting advanced features like lineage tracking and relationships.
"""

# Import base classes and enums
# Federation helper
from ..classes.subentity.lineage.federation_context import FederationContext
from ..classes.subentity.lineage.protocols import (
    DomoEntityLineageProtocol,
    DomoPublicationProtocol,
    DomoSubscriptionProtocol,
    FederationContextProtocol,
)
from ..classes.subentity.lineage.publish_resolver import PublishResolver
from .base import DomoBase, DomoEnum, DomoEnumMixin

# Import entities from existing entities.py module
from .entities import (
    Access,
    DomoEntity,
    DomoEntity_w_Lineage,
    DomoManager,
    DomoSubEntity,
)

__all__ = [
    "Access",
    "DomoBase",
    # Core entities
    "DomoEntity",
    "DomoEntityLineageProtocol",
    "DomoEntity_w_Lineage",
    # Base classes and enums
    "DomoEnum",
    "DomoEnumMixin",
    "DomoManager",
    "DomoPublicationProtocol",
    "DomoSubEntity",
    "DomoSubscriptionProtocol",
    "FederationContext",
    "FederationContextProtocol",
    "PublishResolver",
]
