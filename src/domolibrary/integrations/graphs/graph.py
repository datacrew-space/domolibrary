"""Lineage graph data structure for representing entity relationships."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ...base.entities import DomoEntity_w_Lineage
from ...classes.subentity.lineage.lineage_link import (
    DomoLineage_Link,
    resolve_relationship,
)

__all__ = ["LineageEdge", "LineageGraph", "LineageNode"]


@dataclass
class LineageNode:
    """Core node representation for lineage graph operations.

    Separates data model (LineageNode) from presentation (MermaidNode).
    Designed for graph traversal, deduplication, and relationship tracking.

    All graph construction is synchronous - nodes are created from pre-loaded
    LineageLink objects, no API calls occur during node creation.
    """

    # Core identity
    id: str
    lineage_link: DomoLineage_Link = field(repr=False)

    # Display metadata
    @property
    def name(self) -> str | None:
        """Get name from lineage link."""
        if not self.lineage_link.entity:
            return None
        return self.lineage_link.entity.name

    @property
    def entity_type(self) -> str:
        """Get entity type from lineage link."""
        return self.lineage_link.type

    @property
    def entity(self) -> DomoEntity_w_Lineage | None:
        """Get entity from lineage link."""
        return self.lineage_link.entity if self.lineage_link else None

    def __eq__(self, other: object) -> bool:
        """Equality by ID and entity_type (like DomoLineage_Link)."""
        if not isinstance(other, LineageNode):
            return False
        return self.id == other.id and self.entity_type == other.entity_type

    def __hash__(self) -> int:
        """Hash by ID and entity_type for set/dict operations."""
        return hash((self.id, self.entity_type))

    @property
    def node_key(self) -> tuple[str, str]:
        """Unique key for graph operations: (id, entity_type).

        Always converts ID to string for consistent key comparison.
        """
        return (str(self.id), self.entity_type)

    @classmethod
    def from_lineage_link(cls, link: DomoLineage_Link) -> LineageNode:
        """Create node from lineage link.

        Args:
            link: LineageLink (may or may not have loaded entity)

        Returns:
            LineageNode with available metadata
        """
        return cls(
            id=link.id,
            lineage_link=link,
        )


@dataclass
class LineageEdge:
    """Represents a directed relationship between two nodes in the lineage graph.

    Edges are derived from dependencies and dependents on LineageNodes.
    The edge direction is: dependent_node depends on dependency_node.
    """

    dependent_node: LineageNode  # Node that depends on something
    dependency_node: LineageNode  # Node that is depended upon

    # Edge metadata
    metadata: dict[str, Any] = field(default_factory=dict)

    def __eq__(self, other: object) -> bool:
        """Equality by node keys."""
        if not isinstance(other, LineageEdge):
            return False
        return (
            self.dependent_node.node_key == other.dependent_node.node_key
            and self.dependency_node.node_key == other.dependency_node.node_key
        )

    def __hash__(self) -> int:
        """Hash by node keys."""
        return hash((self.dependent_node.node_key, self.dependency_node.node_key))


@dataclass
class LineageGraph:
    """Format-agnostic lineage graph data structure.

    Manages nodes and edges representing lineage relationships.
    Graph construction is synchronous - operates on pre-loaded
    DomoLineage_Link objects.

    All complex traversal logic should be handled by <entity>.Lineage.get().
    This class only handles deduplication of nodes and edges.
    """

    nodes: set[LineageNode] = field(default_factory=set)
    edges: set[LineageEdge] = field(default_factory=set)
    metadata: dict[str, Any] = field(default_factory=dict)

    def add_node(self, node: LineageNode) -> None:
        """Add node to graph (automatically deduplicates by hash/eq).

        Args:
            node: LineageNode to add
        """
        self.nodes.add(node)

    def add_edge(self, edge: LineageEdge) -> None:
        """Add edge to graph (automatically deduplicates by hash/eq).

        Args:
            edge: LineageEdge to add
        """
        self.edges.add(edge)

    @classmethod
    def from_lineage_links(
        cls,
        links: list[DomoLineage_Link],
    ) -> LineageGraph:
        """Build graph from LineageLink list (synchronous operation).

        Constructs nodes and edges from pre-loaded lineage links.
        All complex traversal logic should be handled by <entity>.Lineage.get()
        before calling this method.

        This method only:
        1. Creates LineageNode objects from links
        2. Creates LineageEdge objects from dependencies/dependents
        3. Deduplicates nodes and edges (via set operations)

        Args:
            links: List of LineageLink with loaded entities and
                   populated dependencies/dependents

        Returns:
            LineageGraph with deduplicated nodes and edges
        """
        graph = cls()

        # Dictionary to track nodes by node_key for edge creation
        node_map: dict[tuple[str, str], LineageNode] = {}

        # First pass: Create all nodes
        for link in links:
            node = LineageNode.from_lineage_link(link)
            graph.add_node(node)
            node_map[node.node_key] = node

        # Second pass: Create edges from dependencies and dependents
        for link in links:
            current_node = node_map.get((str(link.id), link.type))
            if not current_node:
                continue

            # Create edges to dependencies (what this node depends on)
            if hasattr(link, "dependencies") and link.dependencies:
                for dep_link in link.dependencies:
                    dependency_node = node_map.get((str(dep_link.id), dep_link.type))
                    if dependency_node:
                        rel_type = resolve_relationship(
                            current_node.entity_type,
                            dependency_node.entity_type,
                        )
                        edge = LineageEdge(
                            dependent_node=current_node,
                            dependency_node=dependency_node,
                            metadata={"relationship_type": rel_type},
                        )
                        graph.add_edge(edge)

            # Create edges from dependents (what depends on this node)
            if hasattr(link, "dependents") and link.dependents:
                for dep_link in link.dependents:
                    dependent_node = node_map.get((str(dep_link.id), dep_link.type))
                    if dependent_node:
                        rel_type = resolve_relationship(
                            dependent_node.entity_type,
                            current_node.entity_type,
                        )
                        edge = LineageEdge(
                            dependent_node=dependent_node,
                            dependency_node=current_node,
                            metadata={"relationship_type": rel_type},
                        )
                        graph.add_edge(edge)

        return graph


# # Commented out for now - may augment LineageEdge with additional properties later
# @staticmethod
# def _determine_relationship_type(
#     from_entity: Any,
#     to_entity: Any,
# ) -> str:
#     """Determine relationship type between two entities.
#
#     Args:
#         from_entity: Source entity
#         to_entity: Target entity
#
#     Returns:
#         Relationship type string
#     """
#     from_type = getattr(from_entity, "entity_type", "UNKNOWN")
#     to_type = getattr(to_entity, "entity_type", "UNKNOWN")
#
#     if from_type in ("CARD", "PAGE") and to_type == "DATA_SOURCE":
#         return "USES_DATA_FROM"
#
#     if from_type == "DATA_SOURCE" and to_type == "DATA_SOURCE":
#         if hasattr(to_entity, "is_federated") and to_entity.is_federated:
#             return "IS_FEDERATED_FROM"
#         return "IS_DERIVED_FROM"
#
#     if from_type == "DATAFLOW" and to_type == "DATA_SOURCE":
#         return "IS_DERIVED_FROM"
#
#     return "USES_DATA_FROM"
