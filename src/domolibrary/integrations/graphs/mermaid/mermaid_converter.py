"""MermaidConverter — converts LineageGraph to MermaidDiagram via GraphConverter ABC."""

from __future__ import annotations

__all__ = ["MermaidConverter"]

from typing import Literal

from ....classes.subentity.lineage.graph import LineageGraph
from ....classes.subentity.lineage.lineage_link import DomoLineage_Link
from ..converter import GraphConverter
from .mermaid_diagram import MermaidDiagram
from .mermaid_node import MermaidNode
from .mermaid_relationship import MermaidRelationship


class MermaidConverter(GraphConverter):
    """Convert lineage graph to Mermaid diagram."""

    def __init__(self, graph: LineageGraph | None = None):
        """Initialize MermaidConverter with optional LineageGraph.

        Args:
            graph: Optional LineageGraph to convert
        """
        self.graph = graph

    @classmethod
    def from_lineage_links(
        cls,
        links: list[DomoLineage_Link],
    ) -> MermaidConverter:
        """Create a MermaidConverter from lineage links.

        Args:
            links: List of DomoLineage_Link objects

        Returns:
            MermaidConverter with graph created from links
        """
        graph = LineageGraph.from_lineage_links(links)
        return cls(graph=graph)

    @classmethod
    def from_lineage_graph(cls, graph: LineageGraph) -> MermaidConverter:
        """Create a MermaidConverter from an existing LineageGraph.

        Args:
            graph: Existing LineageGraph

        Returns:
            MermaidConverter wrapping the graph
        """
        return cls(graph=graph)

    def convert(
        self,
        graph: LineageGraph | None = None,
        direction: str = "TD",
        include_entity_ids: bool = True,
        title: str | None = None,
        trace_direction: Literal[
            "trace_dependencies", "trace_dependents"
        ] = "trace_dependencies",
        **options,
    ) -> MermaidDiagram:
        """Convert LineageGraph to MermaidDiagram.

        Args:
            graph: LineageGraph to convert. If None, uses self.graph
            direction: Mermaid flow direction (default: "TD")
            include_entity_ids: Whether to include entity IDs
            title: Title for the diagram
            trace_direction: Direction to trace dependencies
            **options: Additional options

        Returns:
            MermaidDiagram representation of the graph
        """
        _ = include_entity_ids
        _ = options

        target_graph = graph or self.graph
        if not target_graph:
            raise ValueError(
                "No graph provided. Pass graph to convert() or use from_lineage_graph()"
            )

        diagram = MermaidDiagram(
            direction=direction,
            title=title,
        )

        mermaid_nodes: dict[tuple[str, str], MermaidNode] = {}

        for node in target_graph.nodes:
            mermaid_node = MermaidNode.from_lineage_node(node=node)
            diagram.add_node(mermaid_node)
            mermaid_nodes[node.node_key] = mermaid_node

        for edge in target_graph.edges:
            dependent = mermaid_nodes.get(edge.dependent_node.node_key)
            dependency = mermaid_nodes.get(edge.dependency_node.node_key)

            if dependent and dependency:
                rel_type = edge.metadata.get("relationship_type", "DEPENDS_ON")
                if trace_direction == "trace_dependencies":
                    relationship = MermaidRelationship(
                        from_node=dependent,
                        to_node=dependency,
                        type=rel_type,
                    )
                else:
                    relationship = MermaidRelationship(
                        from_node=dependency,
                        to_node=dependent,
                        type=rel_type,
                    )
                diagram.add_relationship(relationship)

        return diagram

    def export(self, **options) -> MermaidDiagram:
        """Convert the stored lineage graph to a MermaidDiagram.

        Args:
            **options: Options to pass to convert()

        Returns:
            MermaidDiagram representation of the graph
        """
        return self.convert(**options)

    def export_to_file(
        self,
        file_path: str,
        output: MermaidDiagram | None = None,
        footer_text: str | None = None,
        **options,
    ) -> None:
        """Export Mermaid diagram to markdown file.

        Args:
            file_path: Path to output markdown file
            output: MermaidDiagram to export. If None, converts self.graph
            footer_text: Optional footer text for the markdown
            **options: Additional options to pass to convert()
        """
        if output is None:
            output = self.convert(**options)

        output.export_to_markdown(
            export_file=file_path,
            footer_text=footer_text,
        )
