"""OSI semantic layer model dataclasses with to_dict() serialization."""

from __future__ import annotations

__all__ = [
    "OsiDimension",
    "OsiEntity",
    "OsiMetric",
    "OsiRelationship",
    "OsiSemanticModel",
]

from dataclasses import dataclass, field
from typing import Any

import yaml


def _domo_extension_block(domo_extensions: dict) -> list[dict]:
    """Wrap domo_extensions in the OSI custom_extensions vendor block."""
    return [{"vendor_name": "DOMO", "data": dict(domo_extensions)}]


@dataclass
class OsiEntity:
    """An entity (join key column) in an OSI semantic model.

    Attributes:
        name: Column name
        type: "primary" (left/source side) or "foreign" (right/target side)
        domo_extensions: DOMO-specific metadata to include in custom_extensions
    """

    name: str
    type: str  # "primary" | "foreign"
    domo_extensions: dict = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "custom_extensions": _domo_extension_block(self.domo_extensions),
        }


@dataclass
class OsiDimension:
    """A dimension (non-aggregatable field) in an OSI semantic model.

    Attributes:
        name: Column name
        type: "categorical" or "time"
        description: Human-readable description (from AI Readiness if available)
        synonyms: Alternative names (from AI Readiness if available)
        domo_extensions: DOMO-specific metadata
    """

    name: str
    type: str  # "categorical" | "time"
    description: str = ""
    synonyms: list[str] = field(default_factory=list)
    domo_extensions: dict = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "description": self.description,
            "synonyms": list(self.synonyms),
            "custom_extensions": _domo_extension_block(self.domo_extensions),
        }


# Default expression dialect per the OSI spec (core-spec/spec.yaml).
_DEFAULT_DIALECT = "ANSI_SQL"


def _expression_block(expression: str, dialect: str = _DEFAULT_DIALECT) -> dict:
    """Wrap a flat SQL string in OSI's ``expression.dialects[]`` shape.

    Per the OSI spec (open-semantic-interchange/OSI, core-spec/spec.yaml —
    confirmed identical on this point at both the ``osi-0.1.1-rc1`` tag and
    the current ``0.2.0.dev0`` draft), a metric/field's ``expression`` is
    never a flat string — it's ``{"dialects": [{"dialect": ..., "expression": ...}]}``.
    """
    return {"dialects": [{"dialect": dialect, "expression": expression}]}


@dataclass
class OsiMetric:
    """A metric (aggregatable field) in an OSI semantic model.

    Field names and shape follow the OSI spec's ``metrics[]`` object
    (core-spec/spec.yaml: name, expression.dialects[], description,
    datatype, custom_extensions). Domo-specific derived data — the mapped
    aggregation semantic and the raw Beast Mode ``functions`` — is NOT a
    spec field (there is no ``aggregation`` key in OSI); it lives in
    ``domo_extensions`` instead, alongside the rest of the vendor metadata.

    Attributes:
        name: Metric name
        expression: SQL/Beast Mode expression (resolved — self-contained,
            never a dangling ``DOMO_BEAST_MODE(nnn)`` reference). Stored
            here as a plain string; ``to_dict()`` wraps it in the spec's
            ``dialects[]`` structure.
        datatype: Logical data type (default "UNKNOWN")
        description: Human-readable description
        domo_extensions: DOMO-specific metadata (dataset id, beast mode
            template id, legacy id, raw ``functions``, and the derived
            ``aggregation`` semantic when unambiguous — see
            ``OsiConverter._map_functions_to_aggregation``)
    """

    name: str
    expression: str
    datatype: str = "UNKNOWN"
    description: str = ""
    domo_extensions: dict = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "expression": _expression_block(self.expression),
            "datatype": self.datatype,
            "description": self.description,
            "custom_extensions": _domo_extension_block(self.domo_extensions),
        }


@dataclass
class OsiRelationship:
    """A relationship (JOIN) between two OSI semantic models.

    Attributes:
        from_model: Name of the source/left model
        to_model: Name of the target/right model
        from_field: Join column on the from_model side
        to_field: Join column on the to_model side
        join_type: SQL join type (e.g., "INNER", "LEFT")
        cardinality: Relationship cardinality (omitted from output if None)
    """

    from_model: str
    to_model: str
    from_field: str
    to_field: str
    join_type: str
    cardinality: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "from_model": self.from_model,
            "to_model": self.to_model,
            "from_field": self.from_field,
            "to_field": self.to_field,
            "join_type": self.join_type,
        }
        if self.cardinality is not None:
            result["cardinality"] = self.cardinality
        return result


@dataclass
class OsiSemanticModel:
    """Top-level OSI semantic model for a single source table.

    One OsiSemanticModel is generated per source table (DataModelObject or
    dataset participating in a ViewDefinition join).

    Attributes:
        name: Human-readable model name (from DomoDataset.name if available)
        source_dataset_id: The underlying Domo dataset ID
        description: Model description (from AI_Readiness.unit_of_analysis if set)
        entities: Join key columns
        dimensions: Non-aggregatable fields
        metrics: Aggregatable Beast Mode fields (Phase 1.5)
        relationships: Cross-model JOIN relationships
        domo_extensions: DOMO-specific metadata for custom_extensions block
    """

    name: str
    source_dataset_id: str
    description: str = ""
    entities: list[OsiEntity] = field(default_factory=list)
    dimensions: list[OsiDimension] = field(default_factory=list)
    metrics: list[OsiMetric] = field(default_factory=list)
    relationships: list[OsiRelationship] = field(default_factory=list)
    domo_extensions: dict = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "source_dataset_id": self.source_dataset_id,
            "description": self.description,
            "entities": [e.to_dict() for e in self.entities],
            "dimensions": [d.to_dict() for d in self.dimensions],
            "metrics": [m.to_dict() for m in self.metrics],
            "relationships": [r.to_dict() for r in self.relationships],
            "custom_extensions": _domo_extension_block(self.domo_extensions),
        }

    @property
    def to_yaml(self) -> str:
        return yaml.dump(self.to_dict(), default_flow_style=False, allow_unicode=True)
