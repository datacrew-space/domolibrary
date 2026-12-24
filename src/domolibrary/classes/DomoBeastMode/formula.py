"""Beast mode formula types shared by the beast mode templates and card KPI definitions.

A leaf module: it imports nothing from the classes layer, so both
`DomoBeastMode.template_definition` and `DomoCard.kpi_definition` can import it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = ["ColumnRef", "Formula"]


def _strip_backticks(name: str | None) -> str | None:
    """Strip backticks from a column name if present."""
    if not name:
        return None
    return name.strip("`")


def _extra_keys(obj: dict[str, Any], known: set[str]) -> dict[str, Any]:
    """Return the sub-dict of ``obj`` whose keys are not in ``known``.

    Used to preserve payload keys the typed dataclasses do not model
    explicitly (e.g. ``alias``, ``format``, ``calendar``) so that
    ``to_dict()`` can round-trip the original API dict exactly.
    """
    return {k: v for k, v in obj.items() if k not in known}


# ---------------------------------------------------------------------------
# Column reference — a column used in a formula
# ---------------------------------------------------------------------------


@dataclass
class ColumnRef:
    """A column reference within a formula's columnPositions.

    Attributes:
        column_name: Column name (may include backticks in raw form)
        column_position: Character position in the formula string
    """

    column_name: str
    column_position: int

    @property
    def name(self) -> str:
        """Column name with backticks stripped."""
        return _strip_backticks(self.column_name) or self.column_name

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> ColumnRef:
        return cls(
            column_name=obj.get("columnName", ""),
            column_position=obj.get("columnPosition", 0),
        )

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the API dict this ColumnRef was parsed from."""
        return {
            "columnName": self.column_name,
            "columnPosition": self.column_position,
        }


# ---------------------------------------------------------------------------
# Formula (beast mode)
# ---------------------------------------------------------------------------


@dataclass
class Formula:
    """A beast mode formula in a card's definition.

    Attributes:
        id: Unique formula ID (e.g., "calculation_272e5ef4-...")
        name: Display name
        formula: SQL expression
        status: Validation status (e.g., "VALID")
        data_type: Output data type (e.g., "DECIMAL", "STRING", "LONG")
        column_positions: Columns referenced in the formula
        non_aggregated_columns: Columns used without aggregation
        template_id: Formula template ID
        variable: Whether this is a variable
        persisted_on_data_source: Whether persisted to the dataset
        used_by_other_cards: Whether other cards reference this formula
        reference_count: Number of cards referencing this formula
        is_controlled: Whether this is a controlled formula
        is_aggregatable: Whether the formula result is aggregatable
    """

    id: str = ""
    name: str = ""
    formula: str = ""
    resolved_formula: str | None = None
    status: str | None = None
    data_type: str | None = None
    column_positions: list[ColumnRef] = field(default_factory=list)
    non_aggregated_columns: list[str] = field(default_factory=list)
    template_id: int | None = None
    variable: bool = False
    persisted_on_data_source: bool = False
    used_by_other_cards: bool = False
    reference_count: int = 0
    is_controlled: bool = False
    is_aggregatable: bool = True

    @property
    def referenced_columns(self) -> set[str]:
        """All dataset columns referenced by this formula.

        Combines columnPositions and nonAggregatedColumns,
        stripping backticks from column names.
        """
        cols = {cp.name for cp in self.column_positions}
        cols.update(_strip_backticks(c) for c in self.non_aggregated_columns if c)
        cols.discard(None)
        return cols

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> Formula:
        return cls(
            id=obj.get("id", ""),
            name=obj.get("name", ""),
            formula=obj.get("formula", ""),
            status=obj.get("status"),
            data_type=obj.get("dataType"),
            column_positions=[
                ColumnRef.from_dict(cp) for cp in obj.get("columnPositions", [])
            ],
            non_aggregated_columns=obj.get("nonAggregatedColumns", []),
            template_id=obj.get("templateId"),
            variable=obj.get("variable", False),
            persisted_on_data_source=obj.get("persistedOnDataSource", False),
            used_by_other_cards=obj.get("usedByOtherCards", False),
            reference_count=obj.get("referenceCount", 0),
            is_controlled=obj.get("isControlled", False),
            is_aggregatable=obj.get("isAggregatable", True),
        )

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the API dict for this formula (typed subset).

        NOTE: the parser reads only a subset of a beast mode's fields, so this
        is intentionally lossy relative to the original payload (fields such as
        ``cacheWindow``, ``locked``, ``owner``, ``isAnalytic``, ``bignumber``
        are not modeled and are therefore not emitted).
        """
        out: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "formula": self.formula,
            "variable": self.variable,
            "persistedOnDataSource": self.persisted_on_data_source,
            "usedByOtherCards": self.used_by_other_cards,
            "referenceCount": self.reference_count,
            "isControlled": self.is_controlled,
            "isAggregatable": self.is_aggregatable,
        }
        if self.status is not None:
            out["status"] = self.status
        if self.data_type is not None:
            out["dataType"] = self.data_type
        if self.template_id is not None:
            out["templateId"] = self.template_id
        if self.column_positions:
            out["columnPositions"] = [cp.to_dict() for cp in self.column_positions]
        if self.non_aggregated_columns:
            out["nonAggregatedColumns"] = self.non_aggregated_columns
        return out
