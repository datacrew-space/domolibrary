"""MermaidERDiagram — ER diagram rendering using Mermaid erDiagram syntax.

Unlike MermaidDiagram (which renders flowcharts), this module renders
entity-relationship diagrams with typed columns and cardinality-annotated
relationships. Designed for column-level lineage visualization.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "MermaidERColumn",
    "MermaidERDiagram",
    "MermaidEREntity",
    "MermaidERRelationship",
]


def _sanitize_entity_name(name: str) -> str:
    """Sanitize a name for use as a Mermaid ERD entity identifier.

    Mermaid ERD entity names can contain letters, digits, underscores,
    and some unicode. Spaces and hyphens are replaced with underscores.
    """
    sanitized = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    # Collapse multiple underscores
    sanitized = re.sub(r"_+", "_", sanitized)
    # Strip leading/trailing underscores
    sanitized = sanitized.strip("_")
    return sanitized or "Unknown"


# ---------------------------------------------------------------------------
# MermaidERColumn
# ---------------------------------------------------------------------------


@dataclass
class MermaidERColumn:
    """A column in an ER entity.

    Attributes:
        name: Column name
        col_type: Mermaid ERD attribute type (string, int, timestamp, etc.)
        key: Optional key marker (PK, FK, UK, or combinations like "PK, FK")
        comment: Optional inline comment shown in the diagram (double-quoted)
    """

    name: str
    col_type: str = "string"
    key: str | None = None
    comment: str | None = None

    def to_string(self) -> str:
        """Render as a Mermaid ERD attribute line (inside entity block)."""
        # Mermaid ERD attribute syntax: type name [key] ["comment"]
        parts = [f"        {self.col_type} {self.name}"]
        if self.key:
            parts.append(self.key)
        if self.comment:
            safe = self.comment.replace('"', "'")[:80]
            parts.append(f'"{safe}"')
        return " ".join(parts)


# ---------------------------------------------------------------------------
# MermaidEREntity
# ---------------------------------------------------------------------------


@dataclass
class MermaidEREntity:
    """An entity in an ER diagram with typed columns.

    Attributes:
        id: Unique identifier (used for deduplication and relationship references)
        name: Display name (sanitized for Mermaid output)
        columns: List of columns belonging to this entity
    """

    id: str
    name: str
    columns: list[MermaidERColumn] = field(default_factory=list)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, MermaidEREntity):
            return NotImplemented
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    @property
    def mermaid_name(self) -> str:
        """Sanitized name for Mermaid ERD output."""
        return _sanitize_entity_name(self.name)

    def add_column(self, column: MermaidERColumn) -> None:
        """Add a column if not already present (by name)."""
        if not any(c.name == column.name for c in self.columns):
            self.columns.append(column)
        else:
            # Upgrade key if the new column has a key and existing doesn't
            existing = next(c for c in self.columns if c.name == column.name)
            if column.key and not existing.key:
                existing.key = column.key

    def to_string(self) -> str:
        """Render as a Mermaid ERD entity block."""
        lines = [f"    {self.mermaid_name} {{"]
        for col in self.columns:
            lines.append(col.to_string())
        lines.append("    }")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# MermaidERRelationship
# ---------------------------------------------------------------------------

# Cardinality mapping for Mermaid ERD crow's-foot notation
CARDINALITY_ONE_TO_ONE = "||--||"
CARDINALITY_ONE_TO_MANY = "||--|{"
CARDINALITY_MANY_TO_ONE = "}|--||"
CARDINALITY_MANY_TO_MANY = "}|--|{"
CARDINALITY_ONE_TO_ZERO_OR_ONE = "||--o|"
CARDINALITY_ONE_TO_ZERO_OR_MANY = "||--o{"

# Transformation type → cardinality mapping
TRANSFORMATION_CARDINALITY = {
    "IDENTITY": CARDINALITY_ONE_TO_ONE,
    "TRANSFORMATION": CARDINALITY_ONE_TO_ZERO_OR_ONE,
    "AGGREGATION": CARDINALITY_MANY_TO_ONE,
    "JOIN": CARDINALITY_MANY_TO_MANY,
    "FILTER": CARDINALITY_ONE_TO_ZERO_OR_MANY,
    "SORT": CARDINALITY_ONE_TO_ZERO_OR_MANY,
    "WINDOW": CARDINALITY_ONE_TO_ZERO_OR_MANY,
    "GROUP_BY": CARDINALITY_ONE_TO_ZERO_OR_MANY,
    "CONDITIONAL": CARDINALITY_ONE_TO_ZERO_OR_ONE,
}


@dataclass
class MermaidERRelationship:
    """A relationship between two ER entities.

    Attributes:
        from_entity: Source entity
        to_entity: Target entity
        cardinality: Crow's-foot cardinality string (e.g., "||--|{")
        label: Relationship label (column mapping summary)
        identifying: True = solid line, False = dashed line
    """

    from_entity: MermaidEREntity
    to_entity: MermaidEREntity
    cardinality: str = CARDINALITY_ONE_TO_ONE
    label: str | None = None
    identifying: bool = True

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, MermaidERRelationship):
            return NotImplemented
        return (
            self.from_entity.id == other.from_entity.id
            and self.to_entity.id == other.to_entity.id
        )

    def __hash__(self) -> int:
        return hash((self.from_entity.id, self.to_entity.id))

    def to_string(self) -> str:
        """Render as a Mermaid ERD relationship line."""
        from_name = self.from_entity.mermaid_name
        to_name = self.to_entity.mermaid_name
        separator = "--" if self.identifying else ".."
        # Replace the -- in cardinality with the appropriate separator
        cardinality = self.cardinality.replace("--", separator)
        label_part = f' : "{self.label}"' if self.label else ""
        return f"    {from_name} {cardinality} {to_name}{label_part}"


# ---------------------------------------------------------------------------
# MermaidERDiagram
# ---------------------------------------------------------------------------


@dataclass
class MermaidERDiagram:
    """Complete Mermaid ER diagram with entities and relationships.

    Unlike MermaidDiagram (which renders flowcharts), this renders
    entity-relationship diagrams with typed columns and cardinality
    relationships using the Mermaid erDiagram syntax.
    """

    entities: list[MermaidEREntity] = field(default_factory=list)
    relationships: list[MermaidERRelationship] = field(default_factory=list)
    title: str | None = None

    def find_entity(self, entity_id: str) -> MermaidEREntity | None:
        """Find an entity by its ID."""
        return next((e for e in self.entities if e.id == entity_id), None)

    def add_entity(self, entity: MermaidEREntity) -> MermaidEREntity:
        """Add an entity to the diagram. Returns the existing entity if found."""
        existing = self.find_entity(entity.id)
        if existing:
            # Merge columns from new entity into existing
            for col in entity.columns:
                existing.add_column(col)
            return existing
        self.entities.append(entity)
        return entity

    def add_relationship(self, rel: MermaidERRelationship) -> None:
        """Add a relationship if not already present."""
        if rel not in self.relationships:
            self.relationships.append(rel)
        else:
            # Merge label into existing relationship
            existing = next(
                r
                for r in self.relationships
                if r.from_entity.id == rel.from_entity.id
                and r.to_entity.id == rel.to_entity.id
            )
            if rel.label and existing.label:
                # Append new column mapping to existing label
                existing.label = f"{existing.label}, {rel.label}"
            elif rel.label:
                existing.label = rel.label

    def to_string(self) -> str:
        """Render the complete Mermaid ER diagram."""
        lines = ["erDiagram"]

        for entity in self.entities:
            lines.append(entity.to_string())

        if self.relationships:
            lines.append("")
            for rel in self.relationships:
                lines.append(rel.to_string())

        return "\n".join(lines)

    def export_to_markdown(
        self,
        export_file: str | None = None,
        footer_text: str | None = None,
    ) -> str:
        """Render the diagram as a Markdown document with optional file export."""
        lines = []

        if self.title:
            lines.append(f"# {self.title}")
            lines.append("")

        lines.append(f"**Entities**: {len(self.entities)}")
        lines.append(f"**Relationships**: {len(self.relationships)}")
        lines.append("")

        lines.append("```mermaid")
        lines.append(self.to_string())
        lines.append("```")

        if footer_text:
            lines.append("")
            lines.append(footer_text.strip())

        markdown_content = "\n".join(lines)

        if export_file:
            output_path = Path(export_file)
            output_path.write_text(markdown_content, encoding="utf-8")

        return markdown_content
