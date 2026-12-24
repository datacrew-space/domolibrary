"""OSI semantic model → Mermaid ERD converter.

Converts a list of OsiSemanticModel objects (one Domo data model) into a
MermaidERDiagram using the existing domolibrary ERD infrastructure.

OSI coverage:
    Datasets         → MermaidEREntity nodes
    Entity (primary) → col_type "entity"  + PK key
    Entity (foreign) → col_type "entity"  + FK key
    Dimension (cat)  → col_type "categorical"
    Dimension (time) → col_type "temporal"
    Metric           → col_type "metric"   + expression in comment
    Description      → column comment
    Synonyms         → column comment "syn: a, b"
    Relationship     → MermaidERRelationship
    join_type INNER  → identifying (solid) line
    join_type LEFT   → non-identifying (dashed) line
    cardinality      → crow's-foot notation
    join fields      → relationship label "from_field → to_field"
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..graphs.mermaid.mermaid_erd import (
    CARDINALITY_MANY_TO_MANY,
    CARDINALITY_MANY_TO_ONE,
    CARDINALITY_ONE_TO_ONE,
    CARDINALITY_ONE_TO_ZERO_OR_MANY,
    MermaidERColumn,
    MermaidERDiagram,
    MermaidEREntity,
    MermaidERRelationship,
)
from .models import OsiDimension, OsiMetric, OsiSemanticModel

__all__ = ["OsiMermaidConverter"]

# OSI cardinality strings → Mermaid crow's-foot notation
_CARDINALITY_MAP: dict[str, str] = {
    "one-to-one": CARDINALITY_ONE_TO_ONE,
    "1:1": CARDINALITY_ONE_TO_ONE,
    "one-to-many": "||--|{",
    "1:n": "||--|{",
    "1:m": "||--|{",
    "many-to-one": CARDINALITY_MANY_TO_ONE,
    "n:1": CARDINALITY_MANY_TO_ONE,
    "m:1": CARDINALITY_MANY_TO_ONE,
    "many-to-many": CARDINALITY_MANY_TO_MANY,
    "n:m": CARDINALITY_MANY_TO_MANY,
    "m:n": CARDINALITY_MANY_TO_MANY,
    "n:n": CARDINALITY_MANY_TO_MANY,
}

# SQL join types that produce identifying (solid) relationship lines
_IDENTIFYING_JOINS = {"INNER", "CROSS"}


def _col_name(name: str) -> str:
    """Sanitize a field name to a valid Mermaid ERD attribute identifier."""
    return re.sub(r"[^a-zA-Z0-9_]", "_", name) or "unknown"


def _dim_comment(dim: OsiDimension) -> str | None:
    parts: list[str] = []
    if dim.description:
        parts.append(dim.description)
    if dim.synonyms:
        parts.append("syn: " + ", ".join(dim.synonyms))
    return "; ".join(parts) or None


def _metric_comment(metric: OsiMetric) -> str | None:
    if metric.expression:
        return metric.expression
    return metric.description or None


@dataclass
class OsiMermaidConverter:
    """Convert a list of OsiSemanticModel objects to a MermaidERDiagram.

    Each OsiSemanticModel becomes one entity. Entities, dimensions, and
    metrics become typed columns. Relationships become ERD relationship
    lines with cardinality and join-field labels.

    Example:
        >>> from domolibrary.integrations.osi.mermaid_converter import OsiMermaidConverter
        >>> diagram = OsiMermaidConverter().convert(osi_models, title="DomoStats")
        >>> print(diagram.export_to_markdown())
    """

    def convert(
        self,
        models: list[OsiSemanticModel],
        title: str | None = None,
        simple: bool = False,
    ) -> MermaidERDiagram:
        """Convert OSI models to a Mermaid ERD.

        Args:
            models: OSI semantic models to render.
            title: Optional diagram title.
            simple: When True, render only PK/FK entity columns using the
                standard ``string`` type — no dimension/metric columns, no
                comments.  Produces a minimal diagram that renders reliably
                in all Mermaid environments (VSCode, GitHub, etc.).
                When False (default), render all columns with rich type
                labels and inline description comments.
        """
        diagram = MermaidERDiagram(title=title)
        name_to_entity: dict[str, MermaidEREntity] = {}

        # Pass 1 — build one entity per OSI model
        for model in models:
            entity = MermaidEREntity(id=model.source_dataset_id, name=model.name)

            for ent in model.entities:
                entity.add_column(
                    MermaidERColumn(
                        name=_col_name(ent.name),
                        col_type="string",
                        key="PK" if ent.type == "primary" else "FK",
                    )
                )

            if not simple:
                for dim in model.dimensions:
                    entity.add_column(
                        MermaidERColumn(
                            name=_col_name(dim.name),
                            col_type="temporal"
                            if dim.type == "time"
                            else "categorical",
                            comment=_dim_comment(dim),
                        )
                    )

                for metric in model.metrics:
                    entity.add_column(
                        MermaidERColumn(
                            name=_col_name(metric.name),
                            col_type="metric",
                            comment=_metric_comment(metric),
                        )
                    )

            diagram.add_entity(entity)
            name_to_entity[model.name] = entity

        # Pass 2 — relationships (deduplicated by entity pair via add_relationship)
        for model in models:
            for rel in model.relationships:
                from_ent = name_to_entity.get(rel.from_model)
                to_ent = name_to_entity.get(rel.to_model)
                if from_ent is None or to_ent is None:
                    continue

                cardinality = _CARDINALITY_MAP.get(
                    (rel.cardinality or "").lower(),
                    CARDINALITY_ONE_TO_ZERO_OR_MANY,
                )
                identifying = rel.join_type.upper() in _IDENTIFYING_JOINS
                label = f"{rel.from_field} -> {rel.to_field}"

                diagram.add_relationship(
                    MermaidERRelationship(
                        from_entity=from_ent,
                        to_entity=to_ent,
                        cardinality=cardinality,
                        label=label,
                        identifying=identifying,
                    )
                )

        return diagram
