"""Column-level lineage relationships for Domo entities.

Models field-level lineage edges: how a column in one entity derives from
or is influenced by a column in another entity. Follows the same directional
convention as the existing Relationship and DomoLineage_Link classes:

    from = downstream (consumer/dependent)
    to   = upstream (source/dependency)

Example:
    Card "Revenue" column →QUERIES→ Dataset "revenue_amount" column
    View "Name" column     →DERIVES_FROM→ Source Dataset "Name" column

References:
    - OpenLineage ColumnLineageDatasetFacet (v1-2-0)
    - DataHub DatasetFieldLevelUpstreamLineage
    - Apache Atlas ColumnLineage (SIMPLE/EXPRESSION/SCRIPT)
"""

from __future__ import annotations

__all__ = [
    "ColumnDirectness",
    "ColumnRelationship",
    "ColumnTransformationType",
]

from dataclasses import dataclass
from enum import Enum

from ...base.base import DomoBase, DomoEnumMixin


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class ColumnDirectness(DomoEnumMixin, Enum):
    """How directly an input column contributes to an output column.

    Matches the OpenLineage DIRECT/INDIRECT distinction:
    - DIRECT: output column value is derived from the input column value
    - INDIRECT: input column influences the output but doesn't contribute
      to its value (e.g., used in a WHERE, JOIN, or ORDER BY)
    """

    DIRECT = "DIRECT"
    INDIRECT = "INDIRECT"

    default = DIRECT


class ColumnTransformationType(DomoEnumMixin, Enum):
    """Nature of the transformation between input and output columns.

    Direct transformations:
        IDENTITY: passthrough — output value = input value
        TRANSFORMATION: output value is a function of input value(s)
        AGGREGATION: output value aggregates multiple input rows

    Indirect transformations:
        JOIN: input used in join condition
        GROUP_BY: output is aggregated based on input
        FILTER: input used as filtering condition
        SORT: output is sorted based on input
        WINDOW: output is windowed based on input
        CONDITIONAL: input used in IF/CASE WHEN/COALESCE
    """

    # Direct
    IDENTITY = "IDENTITY"
    TRANSFORMATION = "TRANSFORMATION"
    AGGREGATION = "AGGREGATION"

    # Indirect
    JOIN = "JOIN"
    GROUP_BY = "GROUP_BY"
    FILTER = "FILTER"
    SORT = "SORT"
    WINDOW = "WINDOW"
    CONDITIONAL = "CONDITIONAL"

    default = IDENTITY


# ---------------------------------------------------------------------------
# ColumnRelationship
# ---------------------------------------------------------------------------


@dataclass
class ColumnRelationship(DomoBase):
    """A column-level lineage edge between two entities.

    Direction convention (matches existing Relationship and DomoLineage_Link):
        from = downstream entity (consumer/dependent)
        to   = upstream entity (source/dependency)

    Example for a view joining two datasets:
        ColumnRelationship(
            from_entity_id="view-abc", from_column="Name",
            to_entity_id="dataset-123", to_column="Name",
            transformation_type=IDENTITY, directness=DIRECT,
        )
        ColumnRelationship(
            from_entity_id="view-abc", from_column="Name",
            to_entity_id="dataset-456", to_column="Linked Id",
            transformation_type=JOIN, directness=INDIRECT,
        )

    For ETL dataflows, process_id identifies the specific tile/action:
        ColumnRelationship(
            from_entity_id="dataflow-789", from_column="total_revenue",
            to_entity_id="input-dataset-123", to_column="amount",
            transformation_type=AGGREGATION, directness=DIRECT,
            process_id="action-tile-42",
        )
    """

    # Downstream (consumer) side
    from_entity_id: str
    from_column: str

    # Upstream (source) side
    to_entity_id: str
    to_column: str | None = None

    # Transformation metadata
    transformation_type: ColumnTransformationType = ColumnTransformationType.default
    directness: ColumnDirectness = ColumnDirectness.default

    # Optional: ETL tile/action that performed this transformation
    process_id: str | None = None

    # Optional: the actual expression/formula (e.g., DATEDIFF(minute, a, b))
    expression: str | None = None

    @property
    def is_direct(self) -> bool:
        """Whether this is a DIRECT relationship (output value derives from input)."""
        return self.directness == ColumnDirectness.DIRECT

    @property
    def is_indirect(self) -> bool:
        """Whether this is an INDIRECT relationship (input influences but doesn't contribute to value)."""
        return self.directness == ColumnDirectness.INDIRECT

    @property
    def is_identity(self) -> bool:
        """Whether this is a passthrough (output = input, no transformation)."""
        return self.transformation_type == ColumnTransformationType.IDENTITY

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ColumnRelationship):
            return False
        return (
            self.from_entity_id == other.from_entity_id
            and self.from_column == other.from_column
            and self.to_entity_id == other.to_entity_id
            and self.to_column == other.to_column
            and self.transformation_type == other.transformation_type
            and self.directness == other.directness
            and self.process_id == other.process_id
        )

    def __hash__(self) -> int:
        return hash(
            (
                self.from_entity_id,
                self.from_column,
                self.to_entity_id,
                self.to_column,
                self.transformation_type,
                self.directness,
                self.process_id,
            )
        )
