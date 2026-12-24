"""
DomoDataflow Date and Number Actions

Date and numeric calculation actions in Magic ETL v2.
These correspond to the "Dates and Numbers" category in the Domo ETL UI sidebar.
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
    "DomoDataflow_Action_DateCalculator",
    "DomoDataflow_Action_NumericCalculator",
]


@register_action_type("DateCalculator", category="dates_numbers")
@dataclass
class DomoDataflow_Action_DateCalculator(DomoDataflow_Action_Base):
    """Date Calculator action - performs date calculations.

    Attributes:
        calculations: List of date calculation definitions

    Example:
        >>> date_action = dataflow.get_action_objects("DateCalculator")[0]
        >>> for calc in date_action.calculations:
        ...     print(f"{calc.get('name')}: {calc.get('operation')}")
    """

    calculations: list[dict] = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.calculations = dd.calculations or []
        self.input = dd.input
        self.tables = dd.tables

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """Column relationships for DateCalculator tile.

        Each calculation produces an output column from input columns.
        """
        if not self.calculations or not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        rels: set[ColumnRelationship] = set()

        for calc in self.calculations:
            if not calc:
                continue
            out_col = calc.get("name")
            operation = calc.get("operation") or calc.get("type") or "DATE_CALC"
            source_col = calc.get("valuefield") or calc.get("source") or out_col
            if out_col:
                rels.add(
                    ColumnRelationship(
                        from_entity_id=self.id,
                        from_column=out_col,
                        to_entity_id=upstream_id,
                        to_column=source_col,
                        transformation_type=ColumnTransformationType.TRANSFORMATION,
                        directness=ColumnDirectness.DIRECT,
                        process_id=self.id,
                        expression=operation,
                    )
                )

        return rels


@register_action_type("NumericCalculator", category="dates_numbers")
@dataclass
class DomoDataflow_Action_NumericCalculator(DomoDataflow_Action_Base):
    """Numeric Calculator action - performs numeric calculations.

    Also known as "Calculator" in the Magic ETL UI.

    Attributes:
        calculations: List of calculation definitions

    Example:
        >>> calc_action = dataflow.get_action_objects("NumericCalculator")[0]
        >>> for calc in calc_action.calculations:
        ...     print(f"{calc.get('name')}: {calc.get('operation')}")
    """

    calculations: list[dict] = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.calculations = dd.calculations or []
        self.input = dd.input
        self.tables = dd.tables

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """Column relationships for NumericCalculator tile.

        Each calculation produces an output column from input columns.
        """
        if not self.calculations or not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        rels: set[ColumnRelationship] = set()

        for calc in self.calculations:
            if not calc:
                continue
            out_col = calc.get("name")
            operation = calc.get("operation") or calc.get("type") or "NUMERIC_CALC"
            source_col = calc.get("valuefield") or calc.get("source") or out_col
            if out_col:
                rels.add(
                    ColumnRelationship(
                        from_entity_id=self.id,
                        from_column=out_col,
                        to_entity_id=upstream_id,
                        to_column=source_col,
                        transformation_type=ColumnTransformationType.TRANSFORMATION,
                        directness=ColumnDirectness.DIRECT,
                        process_id=self.id,
                        expression=operation,
                    )
                )

        return rels
