"""MermaidRelationship — represents a relationship between two Mermaid nodes."""

from __future__ import annotations

__all__ = ["MermaidRelationship"]

from dataclasses import dataclass
from typing import Any

from .mermaid_node import MermaidNode


@dataclass
class MermaidRelationship:
    """Represents a relationship between two nodes in a Mermaid diagram."""

    from_node: MermaidNode
    to_node: MermaidNode
    type: str = "DEPENDS_ON"

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, MermaidRelationship):
            return False
        return (
            self.from_node == other.from_node
            and self.to_node == other.to_node
            and self.type == other.type
        )

    def __hash__(self) -> int:
        return hash((self.from_node, self.to_node, self.type))

    def to_string(self, use_alias: bool = False, indentation: int = 4) -> str:
        """Render the relationship as a Mermaid arrow with type label.

        All relationships render as ``A -->|TYPE| B`` including DEPENDS_ON.
        """
        if use_alias and self.from_node.alias:
            from_id = self.from_node.alias
        else:
            from_id = f"{self.from_node.type}_{self.from_node.id}".replace(
                "-", "_"
            ).replace(" ", "_")[:50]

        if use_alias and self.to_node.alias:
            to_id = self.to_node.alias
        else:
            to_id = f"{self.to_node.type}_{self.to_node.id}".replace("-", "_").replace(
                " ", "_"
            )[:50]

        rel_type = self.type or "DEPENDS_ON"
        return f"{' ' * indentation}{from_id} -->|{rel_type}| {to_id}"
