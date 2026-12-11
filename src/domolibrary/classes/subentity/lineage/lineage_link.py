"""Lineage link base and registry for dependency graph construction.

Entity-specific lineage link subclasses are defined alongside their entities
(for example classes/DomoDataset/lineage.py).
"""

from __future__ import annotations

import importlib
from abc import abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ....auth.base import DomoAuth
from ....base.base import DomoBase

__all__ = [
    "DomoLineage_Link",
    "_get_lineage_link_class",
    "_map_entity_type",
    "register_lineage_link",
    "resolve_relationship",
]


def _map_entity_type(entity_type: str) -> str:
    """Map entity type strings to lineage type strings.

    Args:
        entity_type: The entity type string (e.g., "DATA_SOURCE")

    Returns:
        The mapped lineage type string, or the original if no mapping exists
    """
    type_mapping = {
        "DATASET": "DATA_SOURCE",  # legacy alias — API may still return "DATASET"
    }
    return type_mapping.get(entity_type, entity_type)


# Allowed Neo4j relationship types for lineage edges.
ALLOWED_RELATIONSHIPS = frozenset(
    {"DEPENDS_ON", "MANAGED_BY", "CREATED_BY", "QUERIED_BY", "CONTAINS"}
)


def resolve_relationship(from_type: str, to_type: str) -> str:
    """Determine the semantic relationship type between two lineage nodes.

    Uses normalised entity types (DATA_SOURCE, DATAFLOW, CARD, etc.) to pick the
    most descriptive label for the Neo4j edge.

    Rules (evaluated in order):
        SUBSCRIPTION  → PUBLICATION  : MANAGED_BY
        DATA_SOURCE/CARD/PAGE → SUBSCRIPTION : MANAGED_BY
        DATA_SOURCE   → DATAFLOW     : CREATED_BY
        CARD          → DATA_SOURCE  : QUERIED_BY
        PAGE          → CARD         : CONTAINS
        everything else              : DEPENDS_ON

    Args:
        from_type: Normalised entity type of the dependent (downstream) node.
        to_type:   Normalised entity type of the dependency (upstream) node.

    Returns:
        A relationship label string from ``ALLOWED_RELATIONSHIPS``.
    """
    # Subscription managed by publication
    if from_type == "SUBSCRIPTION" and to_type == "PUBLICATION":
        return "MANAGED_BY"

    # Subscriber entities managed by their subscription
    if from_type in {"DATA_SOURCE", "CARD", "PAGE"} and to_type == "SUBSCRIPTION":
        return "MANAGED_BY"

    # Dataflow creates datasets
    if from_type == "DATA_SOURCE" and to_type == "DATAFLOW":
        return "CREATED_BY"

    # Cards query datasets
    if from_type == "CARD" and to_type == "DATA_SOURCE":
        return "QUERIED_BY"

    # Page contains cards
    if from_type == "PAGE" and to_type == "CARD":
        return "CONTAINS"

    return "DEPENDS_ON"


@dataclass
class DomoLineage_Link(DomoBase):
    """Represents a link in the dependency lineage graph.

    **Terminology:**
    Uses dependency graph terminology:

    - **dependencies**: Upstream dependencies (what this entity depends on)
      Example: A card's dependencies are the datasets it uses for data
      Example: A view's dependencies are the datasets it depends on

    - **dependents**: Downstream dependents (what depends on this entity)
      Example: A dataset's dependents are the cards/pages/views that use it

    This matches standard dependency graph terminology and the Domo API structure.
    Note: This is different from composition (e.g., a page "contains" cards).

    The datacenter lineage payload frequently references entities only by ID/type; we
    therefore construct placeholder links with ``entity=None`` and materialize the real
    entity later via [`get_entity`][].  The ``_type`` cache allows those placeholder
    links to behave consistently (hashing, comparisons, rendering) until their backing
    entity is fetched.
    """

    auth: DomoAuth = field(repr=False)
    id: str
    entity: Any = field(repr=False)  # DomoDataset, DomoDataflow, DomoPublication

    _type: str | None = field(
        default=None, repr=False
    )  # Cached type for when entity is None

    dependencies: list[DomoLineage_Link] = field(
        default_factory=list,
        metadata={"description": "Upstream dependencies (what this entity depends on)"},
    )
    dependents: list[DomoLineage_Link] = field(
        default_factory=list,
        metadata={"description": "Downstream dependents (what depends on this entity)"},
    )

    # Whitelist properties for serialization
    __serialize_properties__: ClassVar[tuple[str, ...]] = ("type", "entity")

    @property
    def type(self) -> str:
        """Get the lineage type, derived from entity if available, otherwise from cached _type."""
        if self.entity:
            entity_type = getattr(self.entity, "entity_type", None)
            if entity_type:
                return _map_entity_type(entity_type)

        # Fallback to cached type (for when entity is None during initialization)
        if self._type:
            return self._type

        raise ValueError(
            f"Cannot determine type: entity is None and _type is not set for link {self.id}"
        )

    def __eq__(self, other: object) -> bool:
        """Compare lineage links by ID and entity type, ignoring class name differences.

        This allows different representations of the same entity
        to be considered equal if they share the same ID and entity type.

        Uses entity.entity_type if available, otherwise falls back to self.type.
        """
        # Check if other is an instance of DomoLineage_Link
        if not isinstance(other, DomoLineage_Link):
            return False

        return self.id == other.id and self.type == other.type

    def __hash__(self) -> int:
        return hash((self.id, self.type))

    @abstractmethod
    async def get_entity(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context=None,
    ):
        """
        Get the entity associated with this lineage link.
        Uses self.id and self.auth to fetch the entity.

        This method should be implemented by subclasses to return the appropriate entity.
        """
        raise NotImplementedError("Subclasses must implement this method.")

    @classmethod
    def _create_lineage_links_from_dicts(
        cls,
        link_dicts: list[dict[str, Any]],
        auth: DomoAuth,
    ) -> list[DomoLineage_Link]:
        """
        Create a list of DomoLineage_Link instances from a list of dictionary representations.

        Args:
            link_dicts: List of dictionaries containing link information (id, type, parents, children)
            auth: Authentication object

        Returns:
            List of DomoLineage_Link instances with full parent/child relationships
        """
        links = []
        for link_dict in link_dicts:
            # Get the specific link class for this type
            link_cls = _get_lineage_link_class(link_dict["type"])

            # Recursively create dependencies (parents) and dependents (children)
            dependencies = cls._create_lineage_links_from_dicts(
                link_dicts=link_dict.get("parents", []),
                auth=auth,
            )
            dependents = cls._create_lineage_links_from_dicts(
                link_dicts=link_dict.get("children", []),
                auth=auth,
            )

            nl = link_cls(
                auth=auth,
                id=link_dict["id"],
                entity=None,  # Placeholder - entity not loaded yet
                _type=link_dict["type"],
                dependencies=dependencies,
                dependents=dependents,
            )

            links.append(nl)

        return links

    @classmethod
    def from_dict(
        cls,
        lineage_api_obj: dict[str, Any],
        auth: DomoAuth,
    ) -> DomoLineage_Link:
        """
        Create a DomoLineage_Link from a lineage API object dict.
        Gets the appropriate link class based on the 'type' field.
        """
        # Get the specific link class for this type
        link_cls = _get_lineage_link_class(lineage_api_obj["type"])

        return link_cls(
            auth=auth,
            id=lineage_api_obj["id"],
            entity=None,  # Placeholder - entity not loaded yet
            _type=lineage_api_obj["type"],
            dependents=cls._create_lineage_links_from_dicts(
                lineage_api_obj.get("children", []), auth=auth
            ),
            dependencies=cls._create_lineage_links_from_dicts(
                lineage_api_obj.get("parents", []), auth=auth
            ),
        )


# ============================================================================
# Registry and Decorator for Lineage Links
# ============================================================================

_LINEAGE_LINK_REGISTRY: dict[str, type[DomoLineage_Link]] = {}
_LAZY_LINEAGE_LINK_IMPORTS: dict[str, str] = {
    "DATA_SOURCE": "domolibrary.classes.DomoDataset.lineage",
    "DATASET": "domolibrary.classes.DomoDataset.lineage",  # legacy alias
    "DATAFLOW": "domolibrary.classes.DomoDataflow.lineage",
    "CARD": "domolibrary.classes.DomoCard.lineage",
    "PAGE": "domolibrary.classes.DomoPage.lineage",
    # The Everywhere links resolve entities through the entity dispatch registry,
    # so the lazy import has to load the entity module that fills it.
    "PUBLICATION": "domolibrary.classes.DomoEverywhere.core",
    "SUBSCRIPTION": "domolibrary.classes.DomoEverywhere.core",
}


def register_lineage_link(link_type: str):
    """Decorator to register a DomoLineage_Link subclass by datacenter type string."""

    def decorator(cls: type[DomoLineage_Link]) -> type[DomoLineage_Link]:
        _LINEAGE_LINK_REGISTRY[link_type] = cls
        return cls

    return decorator


def _attempt_lazy_link_import(link_type: str) -> None:
    # The one remaining dynamic import for link classes. A traversal can reach a
    # link type whose entity module the caller never imported, and the link
    # modules import the entity classes above this module, so they cannot be
    # imported here at module level. tests/unit/lineage_registration_tests.py
    # checks every type in a fresh interpreter.
    module_path = _LAZY_LINEAGE_LINK_IMPORTS.get(link_type)
    if not module_path:
        return
    try:
        importlib.import_module(module_path)
    except ModuleNotFoundError:
        return


def _get_lineage_link_class(link_type: str) -> type[DomoLineage_Link]:
    cls = _LINEAGE_LINK_REGISTRY.get(link_type)
    if cls is None:
        _attempt_lazy_link_import(link_type)
        cls = _LINEAGE_LINK_REGISTRY.get(link_type)
    if cls is None:
        raise ValueError(
            f"No lineage link registered for type '{link_type}'. "
            f"Known types: {sorted(_LINEAGE_LINK_REGISTRY.keys())}"
        )
    return cls
