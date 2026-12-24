"""Neo4j Cypher query converter for lineage graphs."""

from __future__ import annotations

from ...classes.subentity.lineage.graph import LineageEdge, LineageGraph, LineageNode
from ...classes.subentity.lineage.publish_models import Origin
from .converter import GraphConverter

__all__ = ["Neo4jConverter"]


class Neo4jConverter(GraphConverter):
    """Convert lineage graph to Neo4j Cypher queries."""

    def convert(
        self,
        graph: LineageGraph,
        **options,
    ) -> list[str]:
        """Convert LineageGraph to Cypher CREATE queries.

        Args:
            graph: LineageGraph with nodes and edges
            **options: Additional options (unused)

        Returns:
            List of Cypher queries (nodes first, then relationships)
        """
        queries: list[str] = []

        # Generate node creation queries
        queries.append("// Create nodes")
        for node in graph.nodes:
            labels = f":{node.entity_type}:DomoEntity"
            props = self._format_properties(node)
            query = f"CREATE (n{labels} {props})"
            queries.append(query)

        queries.append("")
        queries.append("// Create relationships")

        # Generate relationship creation queries
        for edge in graph.edges:
            query = self._build_relationship_query(edge)
            queries.append(query)

        return queries

    def _format_properties(self, node: LineageNode) -> str:
        """Format node properties as Cypher map.

        Args:
            node: LineageNode

        Returns:
            Cypher property map string
        """
        props = {
            "id": node.id,
            "name": node.name or "Unnamed",
            "entity_type": node.entity_type,
        }

        if node.entity and getattr(node.entity, "auth", None):
            props["domo_instance"] = node.entity.auth.domo_instance

        origin = getattr(node.entity, "origin", None)
        if origin in (Origin.PUBLISHED, Origin.FEDERATED):
            props["origin"] = origin.value

        # Format as Cypher map
        prop_strs = []
        for key, value in props.items():
            if isinstance(value, bool):
                prop_strs.append(f"{key}: {str(value).lower()}")
            elif isinstance(value, str):
                # Escape single quotes in string values
                escaped_value = value.replace("'", "\\'")
                prop_strs.append(f"{key}: '{escaped_value}'")
            else:
                prop_strs.append(f"{key}: {value}")

        return "{" + ", ".join(prop_strs) + "}"

    def _build_relationship_query(self, edge: LineageEdge) -> str:
        """Build Cypher query for a lineage edge.

        Args:
            edge: LineageEdge connecting dependent -> dependency

        Returns:
            Cypher query to create the relationship
        """
        dependent_id, dependent_type = edge.dependent_node.node_key
        dependency_id, dependency_type = edge.dependency_node.node_key

        relationship_type = edge.metadata.get("relationship_type", "DEPENDS_ON")

        return "\n".join(
            [
                f"MATCH (start:{dependent_type} {{id: '{dependent_id}'}})",
                f"MATCH (end:{dependency_type} {{id: '{dependency_id}'}})",
                f"CREATE (start)-[r:{relationship_type}]->(end)",
            ]
        )

    def export_to_file(
        self,
        output: list[str],
        file_path: str,
        **options,
    ) -> None:
        """Export Cypher queries to .cypher file.

        Args:
            output: List of Cypher queries from convert()
            file_path: Destination file path
            **options: Additional options (unused)
        """
        with open(file_path, "w", encoding="utf-8") as f:
            for query in output:
                f.write(query)
                if not query.startswith("//"):
                    f.write(";")
                f.write("\n\n")
