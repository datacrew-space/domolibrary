"""
DomoDataflow Filter Actions

Filter and data cleaning actions in Magic ETL v2.
These correspond to the "Filter" category in the Domo ETL UI sidebar.
"""

from __future__ import annotations

from dataclasses import dataclass

from ....utils import DictDot as util_dd
from ...subentity.column_relationship import (
    ColumnDirectness,
    ColumnRelationship,
    ColumnTransformationType,
)
from .base import DomoDataflow_Action_Base, register_action_type

__all__ = [
    "DomoDataflow_Action_Filter",
    "DomoDataflow_Action_Unique",
]


@register_action_type("Filter", category="filter")
@dataclass
class DomoDataflow_Action_Filter(DomoDataflow_Action_Base):
    """Filter action - filters rows based on conditions.

    Attributes:
        filter_list: List of filter conditions

    Example:
        >>> filter_action = dataflow.get_action_objects("Filter")[0]
        >>> print(filter_action.filter_list)
    """

    filter_list: list[dict] = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.filter_list = dd.filterList or []
        self.input = dd.input
        self.tables = dd.tables

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """Column relationships for Filter tile.

        Filtered columns → INDIRECT/FILTER
        All other columns → DIRECT/IDENTITY (passthrough)
        """
        if not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        rels: set[ColumnRelationship] = set()
        filter_columns: set[str] = set()

        # Extract columns used in filter conditions
        for condition in self.filter_list or []:
            if not condition:
                continue
            col = (
                condition.get("column")
                or condition.get("field")
                or condition.get("name")
            )
            if col:
                filter_columns.add(col)
                rels.add(
                    ColumnRelationship(
                        from_entity_id=self.id,
                        from_column=col,
                        to_entity_id=upstream_id,
                        to_column=col,
                        transformation_type=ColumnTransformationType.FILTER,
                        directness=ColumnDirectness.INDIRECT,
                        process_id=self.id,
                    )
                )

        return rels


@register_action_type("Unique", category="filter")
@dataclass
class DomoDataflow_Action_Unique(DomoDataflow_Action_Base):
    """Unique action - removes duplicate rows.

    Also known as "Remove Duplicates" in the Magic ETL UI.

    Attributes:
        fields: Columns to consider for uniqueness
        count_rows: Whether to add a count column

    Example:
        >>> unique_action = dataflow.get_action_objects("Unique")[0]
        >>> print(f"Deduping on: {unique_action.dedup_columns}")
    """

    fields: list[dict] = None
    count_rows: bool = False
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.fields = dd.fields or []
        self.count_rows = dd.countRows or False
        self.input = dd.input
        self.tables = dd.tables

    @property
    def dedup_columns(self) -> list[str]:
        """Get list of columns used for deduplication."""
        if not self.fields:
            return []
        return [f.get("name") for f in self.fields if f.get("name")]

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """Column relationships for Unique (Remove Duplicates) tile.

        Dedup columns → INDIRECT/GROUP_BY (used for deduplication)
        """
        if not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        rels: set[ColumnRelationship] = set()

        for col in self.dedup_columns:
            rels.add(
                ColumnRelationship(
                    from_entity_id=self.id,
                    from_column=col,
                    to_entity_id=upstream_id,
                    to_column=col,
                    transformation_type=ColumnTransformationType.GROUP_BY,
                    directness=ColumnDirectness.INDIRECT,
                    process_id=self.id,
                )
            )

        return rels
