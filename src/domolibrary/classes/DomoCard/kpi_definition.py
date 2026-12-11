"""Typed classes for Domo card kpi definitions.

Models the kpi definition API response as structured dataclasses
with `from_dict` classmethods, replacing raw dict access with
typed properties and methods.

Structure:
    KpiDefinition
    ├── subscriptions: dict[str, Subscription]
    │   └── Subscription
    │       ├── columns: list[ColumnMapping]
    │       ├── filters: list[Filter]
    │       ├── orderBy: list[SortColumn]
    │       └── groupBy: list[GroupByColumn]
    ├── formulas: list[Formula]
    │   └── Formula
    │       ├── id, name, formula, status, dataType
    │       ├── columnPositions: list[ColumnRef]
    │       └── nonAggregatedColumns: list[str]
    ├── charts: dict
    └── segments: dict

    ColumnSchema
    ├── id, name, type
    ├── isCalculation, isAggregatable
    └── sourceId
"""

from __future__ import annotations

__all__ = [
    "ColumnMapping",
    "ColumnRef",
    "ColumnSchema",
    "Filter",
    "Formula",
    "GroupByColumn",
    "KpiDefinition",
    "SortColumn",
    "Subscription",
]

from dataclasses import dataclass, field
from typing import Any, ClassVar

from ...base.exceptions import DomoError
from ...utils.logging import get_colored_logger

logger = get_colored_logger()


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
# Column mapping — axis mapping in a subscription
# ---------------------------------------------------------------------------


@dataclass
class ColumnMapping:
    """A column mapped to a chart axis in a subscription.

    Either `column` (raw dataset field) or `formula_id` (beast mode reference)
    will be set, not both.

    Attributes:
        column: Raw dataset column name (or None if formula_id)
        formula_id: Beast mode calculation ID (or None if raw column)
        mapping: Chart axis mapping (e.g., "ITEM", "VALUE", "LABEL")
    """

    _KNOWN_KEYS: ClassVar[set[str]] = {"column", "formulaId", "mapping", "aggregation"}

    column: str | None = None
    formula_id: str | None = None
    mapping: str | None = None
    aggregation: str | None = None
    extras: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def is_formula(self) -> bool:
        """Whether this mapping references a beast mode."""
        return self.formula_id is not None

    @property
    def name(self) -> str | None:
        """Column name with backticks stripped, or None if formula reference."""
        return _strip_backticks(self.column) if self.column else None

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> ColumnMapping:
        return cls(
            column=obj.get("column"),
            formula_id=obj.get("formulaId"),
            mapping=obj.get("mapping"),
            aggregation=obj.get("aggregation"),
            extras=_extra_keys(obj, cls._KNOWN_KEYS),
        )

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the API dict this ColumnMapping was parsed from.

        Omits keys whose value is None; preserves any unmodeled keys
        (``alias``, ``format``, ``calendar``, ...) captured in ``extras``.
        """
        out: dict[str, Any] = {}
        if self.column is not None:
            out["column"] = self.column
        if self.formula_id is not None:
            out["formulaId"] = self.formula_id
        if self.aggregation is not None:
            out["aggregation"] = self.aggregation
        if self.mapping is not None:
            out["mapping"] = self.mapping
        out.update(self.extras)
        return out


# ---------------------------------------------------------------------------
# Filter
# ---------------------------------------------------------------------------


@dataclass
class Filter:
    """A filter applied to a subscription.

    The `column` field can be a raw column name or a formula ID
    (starting with "calculation_").

    Attributes:
        column: Column name or formula ID
        values: Filter values
        filter_type: Filter type (e.g., "LEGACY")
        operand: Filter operand (e.g., "IN", "NOT_IN", "EQUALS")
        data_type: Data type of the column (e.g., "string", "numeric")
    """

    _KNOWN_KEYS: ClassVar[set[str]] = {
        "column",
        "values",
        "filterType",
        "operand",
        "dataType",
    }

    column: str | None = None
    values: list[Any] = field(default_factory=list)
    filter_type: str | None = None
    operand: str | None = None
    data_type: str | None = None
    extras: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def is_formula(self) -> bool:
        """Whether this filter references a beast mode."""
        return bool(self.column and self.column.startswith("calculation_"))

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> Filter:
        return cls(
            column=obj.get("column"),
            values=obj.get("values", []),
            filter_type=obj.get("filterType"),
            operand=obj.get("operand"),
            data_type=obj.get("dataType"),
            extras=_extra_keys(obj, cls._KNOWN_KEYS),
        )

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the API dict this Filter was parsed from."""
        out: dict[str, Any] = {}
        if self.column is not None:
            out["column"] = self.column
        out["values"] = self.values
        if self.filter_type is not None:
            out["filterType"] = self.filter_type
        if self.operand is not None:
            out["operand"] = self.operand
        if self.data_type is not None:
            out["dataType"] = self.data_type
        out.update(self.extras)
        return out


# ---------------------------------------------------------------------------
# Sort and group-by columns
# ---------------------------------------------------------------------------


@dataclass
class SortColumn:
    """A sort specification in a subscription.

    Attributes:
        column: Raw column name (or None if formula_id)
        formula_id: Beast mode calculation ID (or None if raw column)
        order: Sort direction ("ASCENDING" or "DESCENDING")
    """

    _KNOWN_KEYS: ClassVar[set[str]] = {"column", "formulaId", "order", "aggregation"}

    column: str | None = None
    formula_id: str | None = None
    order: str | None = None
    aggregation: str | None = None
    extras: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def is_formula(self) -> bool:
        return self.formula_id is not None

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> SortColumn:
        return cls(
            column=obj.get("column"),
            formula_id=obj.get("formulaId"),
            order=obj.get("order"),
            aggregation=obj.get("aggregation"),
            extras=_extra_keys(obj, cls._KNOWN_KEYS),
        )

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the API dict this SortColumn was parsed from."""
        out: dict[str, Any] = {}
        if self.column is not None:
            out["column"] = self.column
        if self.formula_id is not None:
            out["formulaId"] = self.formula_id
        if self.aggregation is not None:
            out["aggregation"] = self.aggregation
        if self.order is not None:
            out["order"] = self.order
        out.update(self.extras)
        return out


@dataclass
class GroupByColumn:
    """A group-by column in a subscription.

    Attributes:
        column: Raw column name (or None if formula_id)
        formula_id: Beast mode calculation ID (or None if raw column)
    """

    _KNOWN_KEYS: ClassVar[set[str]] = {"column", "formulaId"}

    column: str | None = None
    formula_id: str | None = None
    extras: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def is_formula(self) -> bool:
        return self.formula_id is not None

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> GroupByColumn:
        return cls(
            column=obj.get("column"),
            formula_id=obj.get("formulaId"),
            extras=_extra_keys(obj, cls._KNOWN_KEYS),
        )

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the API dict this GroupByColumn was parsed from."""
        out: dict[str, Any] = {}
        if self.column is not None:
            out["column"] = self.column
        if self.formula_id is not None:
            out["formulaId"] = self.formula_id
        out.update(self.extras)
        return out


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


# ---------------------------------------------------------------------------
# Subscription
# ---------------------------------------------------------------------------


@dataclass
class Subscription:
    """A subscription within a kpi definition (typically "main").

    Attributes:
        name: Subscription name (e.g., "main")
        columns: Column-to-axis mappings
        filters: Applied filters
        order_by: Sort specifications
        group_by: Group-by columns
        fiscal: Whether fiscal calendar is used
        projection: Whether projection is enabled
        distinct: Whether DISTINCT is applied
    """

    _KNOWN_KEYS: ClassVar[set[str]] = {
        "name",
        "columns",
        "filters",
        "orderBy",
        "groupBy",
        "fiscal",
        "projection",
        "distinct",
    }

    name: str = ""
    columns: list[ColumnMapping] = field(default_factory=list)
    filters: list[Filter] = field(default_factory=list)
    order_by: list[SortColumn] = field(default_factory=list)
    group_by: list[GroupByColumn] = field(default_factory=list)
    fiscal: bool = False
    projection: bool = False
    distinct: bool = False
    extras: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> Subscription:
        return cls(
            name=obj.get("name", ""),
            columns=[ColumnMapping.from_dict(c) for c in obj.get("columns", [])],
            filters=[Filter.from_dict(f) for f in obj.get("filters", [])],
            order_by=[SortColumn.from_dict(o) for o in obj.get("orderBy", [])],
            group_by=[GroupByColumn.from_dict(g) for g in obj.get("groupBy", [])],
            fiscal=obj.get("fiscal", False),
            projection=obj.get("projection", False),
            distinct=obj.get("distinct", False),
            extras=_extra_keys(obj, cls._KNOWN_KEYS),
        )

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the API dict this Subscription was parsed from.

        Preserves unmodeled subscription-level keys (``limit``, ``dateGrain``,
        ``dateRangeFilter``, ...) captured in ``extras`` so the round-trip is
        exact.
        """
        out: dict[str, Any] = {
            "name": self.name,
            "columns": [c.to_dict() for c in self.columns],
            "filters": [f.to_dict() for f in self.filters],
            "orderBy": [o.to_dict() for o in self.order_by],
            "groupBy": [g.to_dict() for g in self.group_by],
            "fiscal": self.fiscal,
            "projection": self.projection,
            "distinct": self.distinct,
        }
        out.update(self.extras)
        return out


# ---------------------------------------------------------------------------
# Column schema — dataset column metadata
# ---------------------------------------------------------------------------


@dataclass
class ColumnSchema:
    """A column in the dataset schema from the kpi definition.

    Attributes:
        id: Column ID (usually same as name)
        name: Column display name
        type: Data type (e.g., "numeric", "string")
        is_calculation: Whether this is a beast mode column
        is_aggregatable: Whether the column can be aggregated
        source_id: Source dataset ID
        hidden: Whether the column is hidden
        order: Column order in the dataset
    """

    id: str = ""
    name: str = ""
    type: str | None = None
    is_calculation: bool = False
    is_aggregatable: bool = True
    source_id: str | None = None
    hidden: bool = False
    order: int = 0

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> ColumnSchema:
        return cls(
            id=obj.get("id", ""),
            name=obj.get("name", ""),
            type=obj.get("type"),
            is_calculation=obj.get("isCalculation", False),
            is_aggregatable=obj.get("isAggregatable", True),
            source_id=obj.get("sourceId"),
            hidden=obj.get("hidden", False),
            order=obj.get("order", 0),
        )

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the API dict for this column schema (typed subset).

        NOTE: the parser reads only a subset of the dataset schema fields, so
        this is intentionally lossy (``isEncrypted``, ``isControlled``,
        ``value``, ``templateId`` are not modeled and are not emitted).
        """
        out: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "isCalculation": self.is_calculation,
            "isAggregatable": self.is_aggregatable,
            "hidden": self.hidden,
            "order": self.order,
        }
        if self.type is not None:
            out["type"] = self.type
        if self.source_id is not None:
            out["sourceId"] = self.source_id
        return out


# ---------------------------------------------------------------------------
# KpiDefinition — top-level container
# ---------------------------------------------------------------------------


@dataclass
class KpiDefinition:
    """Typed representation of a card's kpi definition.

    Provides structured access to subscriptions, formulas, and column schema
    with convenience properties for common queries.

    Usage:
        kpi = KpiDefinition.from_dict(api_response)
        kpi.main.columns           # list[ColumnMapping]
        kpi.formula_by_id[...]     # Formula lookup
        kpi.used_columns           # set[str] of all columns used
        kpi.available_columns      # list[ColumnSchema] of all dataset columns
    """

    subscriptions: dict[str, Subscription] = field(default_factory=dict)
    formulas: list[Formula] = field(default_factory=list)
    charts: dict[str, Any] = field(default_factory=dict)
    segments: dict[str, Any] = field(default_factory=dict)
    conditional_formats: list[dict] = field(default_factory=list)
    annotations: list[dict] = field(default_factory=list)
    slicers: list[dict] = field(default_factory=list)
    title: str | None = None
    description: str | None = None
    chart_version: str | None = None
    allow_table_drill: bool = False
    input_table: bool = False
    modified: int | None = None

    # Column schema (from top-level `columns` in API response)
    columns_schema: list[ColumnSchema] = field(default_factory=list)

    # ---- Convenience properties ----

    @property
    def main(self) -> Subscription:
        """The main subscription (most common use case)."""
        return self.subscriptions.get("main", Subscription())

    @property
    def formula_by_id(self) -> dict[str, Formula]:
        """Lookup dict of formulas by their calculation ID."""
        return {f.id: f for f in self.formulas}

    @property
    def used_columns(self) -> set[str]:  # noqa: C901
        """All dataset columns used by this card.

        Resolves formula references to their underlying columns.
        Combines columns from:
        - Subscription column mappings
        - Subscription filters
        - Subscription orderBy
        - Subscription groupBy
        - All formula columnPositions and nonAggregatedColumns
        """
        fields: set[str] = set()
        formula_lookup = self.formula_by_id

        def _resolve_column_or_formula(
            column: str | None, formula_id: str | None
        ) -> None:
            """Add a column name or resolve a formula reference."""
            if formula_id:
                formula = formula_lookup.get(formula_id)
                if formula:
                    fields.update(formula.referenced_columns)
            elif column:
                if column.startswith("calculation_"):
                    formula = formula_lookup.get(column)
                    if formula:
                        fields.update(formula.referenced_columns)
                else:
                    fields.add(_strip_backticks(column) or column)

        # From all subscriptions
        for sub in self.subscriptions.values():
            for mapping in sub.columns:
                _resolve_column_or_formula(mapping.column, mapping.formula_id)

            for f in sub.filters:
                _resolve_column_or_formula(f.column, None)

            for o in sub.order_by:
                _resolve_column_or_formula(o.column, o.formula_id)

            for g in sub.group_by:
                _resolve_column_or_formula(g.column, g.formula_id)

        # From all formulas (catches formulas not directly referenced in subscriptions)
        for formula in self.formulas:
            fields.update(formula.referenced_columns)

        fields.discard(None)
        return fields

    @property
    def available_columns(self) -> list[str]:
        """All available column names from the dataset schema."""
        return [c.name for c in self.columns_schema if c.name]

    @property
    def unused_columns(self) -> set[str]:
        """Dataset columns NOT used by this card."""
        return set(self.available_columns) - self.used_columns

    @property
    def beast_modes(self) -> list[Formula]:
        """All beast mode formulas (non-variable calculations)."""
        return [f for f in self.formulas if not f.variable]

    def resolve_unresolved_formulas(self, dataset_formulas: Any) -> None:  # noqa: C901
        """Resolve formula IDs that aren't in the card's own formulas list.

        Card definitions only include card-level beast modes. Dataset-level
        beast modes are referenced by their ``calculation_xxx`` legacy ID
        but their definitions live in the template API. This method resolves
        them using the dataset's Formulas manager.

        After calling this, ``formula_by_id`` will include dataset-level
        formulas, and ``used_columns`` will correctly resolve them.

        Args:
            dataset_formulas: DomoDataset_FormulasManager with loaded beast modes
        """
        if not dataset_formulas or not dataset_formulas.beast_modes:
            return

        # Build lookup from dataset-level beast modes
        dataset_lookup = dataset_formulas.formula_by_legacy_id
        if not dataset_lookup:
            return

        existing_ids = {f.id for f in self.formulas}

        # Find unresolved formula IDs in subscriptions
        unresolved_ids: set[str] = set()

        for sub in self.subscriptions.values():
            for mapping in sub.columns:
                if mapping.formula_id and mapping.formula_id not in existing_ids:
                    unresolved_ids.add(mapping.formula_id)

            for gb in sub.group_by:
                if gb.formula_id and gb.formula_id not in existing_ids:
                    unresolved_ids.add(gb.formula_id)

            for o in sub.order_by:
                if o.formula_id and o.formula_id not in existing_ids:
                    unresolved_ids.add(o.formula_id)

            for f in sub.filters:
                if (
                    f.column
                    and f.column.startswith("calculation_")
                    and f.column not in existing_ids
                ):
                    unresolved_ids.add(f.column)

        # Resolve and add
        for calc_id in unresolved_ids:
            template = dataset_lookup.get(calc_id)
            if template:
                self.formulas.append(template.to_formula())

    async def resolve_domo_beast_mode_refs(
        self,
        auth: Any,
        *,
        context: Any = None,
        **context_kwargs,
    ) -> None:
        """Resolve DOMO_BEAST_MODE(nnn) references in all formulas.

        Domo beast modes can reference other beast modes using the syntax
        ``DOMO_BEAST_MODE(template_id)``. This method fetches the referenced
        templates and populates ``resolved_formula`` on each Formula that
        contains such references.

        Args:
            auth: Authentication object for API requests
            context: Optional RouteContext for request configuration
        """
        import re

        from ...client.context import RouteContext
        from ...routes import beastmode as beastmode_routes

        _DOMO_BM_RE = re.compile(r"DOMO_BEAST_MODE\((\d+)\)")
        context = RouteContext.build_context(context=context, **context_kwargs)

        # Collect all unique template IDs referenced across all formulas
        all_refs: dict[int, Any] = {}  # template_id -> BeastModeTemplate
        for formula in self.formulas:
            for match in _DOMO_BM_RE.findall(formula.formula or ""):
                tid = int(match)
                if tid not in all_refs:
                    all_refs[tid] = None

        if not all_refs:
            return

        # Fetch all referenced templates
        for tid in all_refs:
            try:
                res = await beastmode_routes.get_beastmode_by_id(
                    auth=auth,
                    beastmode_id=str(tid),
                    include_hidden=True,
                    context=context,
                )
                if res.is_success:
                    from ..DomoBeastMode.template_definition import BeastModeTemplate

                    all_refs[tid] = BeastModeTemplate.from_dict(res.response)
            except DomoError as e:
                await logger.warning(
                    f"beast mode {tid} not resolved: {type(e).__name__}: {e}"
                )

        # Populate resolved_formula on each formula
        for formula in self.formulas:
            refs_in_formula = _DOMO_BM_RE.findall(formula.formula or "")
            if not refs_in_formula:
                continue
            resolved = formula.formula
            for tid_str in refs_in_formula:
                tid = int(tid_str)
                template = all_refs.get(tid)
                if template:
                    resolved = resolved.replace(
                        f"DOMO_BEAST_MODE({tid})",
                        f"({template.expression})",
                    )
            formula.resolved_formula = resolved

    def to_dict(self) -> dict[str, Any]:
        """Reconstruct the full create/definition envelope.

        Returns the ``{"definition": {...}, "columns": [...]}`` envelope.

        **Important**: The Domo Content API has different formats for GET vs
        CREATE (PUT /content/v3/cards/kpi):

        - **GET** (read existing card): ``formulas``, ``annotations``, and
          ``conditionalFormats`` are returned as **arrays**.
        - **CREATE** (PUT new card): ``formulas``, ``annotations``, and
          ``conditionalFormats`` must be **objects** with change-tracking
          sub-keys:

          - ``formulas``: ``{"dsUpdated": [], "dsDeleted": [], "card": [...]}``
          - ``annotations``: ``{"new": [], "modified": [], "deleted": []}``
          - ``conditionalFormats``: ``{"card": [...], "datasource": []}``

        This method produces the **CREATE** format.  If you need the GET format
        (e.g. for round-trip comparison), use [`to_get_dict`][].

        The subscriptions, charts and "chrome" fields round-trip exactly; the
        ``formulas`` and dataset ``columns`` are reconstructed from the typed
        subset the parser reads and are therefore lossy (see ``Formula.to_dict``
        and ``ColumnSchema.to_dict``).
        """
        definition: dict[str, Any] = {
            "subscriptions": {
                name: sub.to_dict() for name, sub in self.subscriptions.items()
            },
            # CREATE format: formulas/annotations/conditionalFormats are objects
            # with change-tracking sub-keys, NOT arrays.
            "formulas": {
                "dsUpdated": [],
                "dsDeleted": [],
                "card": [f.to_dict() for f in self.formulas],
            },
            "conditionalFormats": {
                "card": self.conditional_formats,
                "datasource": [],
            },
            "annotations": {
                "new": self.annotations,
                "modified": [],
                "deleted": [],
            },
            "slicers": self.slicers,
            "title": self.title,
            "chartVersion": self.chart_version,
            "charts": self.charts,
            "allowTableDrill": self.allow_table_drill,
            "segments": self.segments,
            "inputTable": self.input_table,
        }
        if self.description is not None:
            definition["description"] = self.description
        # Do NOT include 'modified' on create — it's server-assigned.

        return {
            "definition": definition,
            "columns": [c.to_dict() for c in self.columns_schema],
        }

    def to_get_dict(self) -> dict[str, Any]:
        """Reconstruct the GET-format envelope (arrays for formulas/annotations/conditionalFormats).

        Use this when you want to compare against the raw API GET response.
        For card creation, use [`to_dict`][] (the CREATE format).
        """
        definition: dict[str, Any] = {
            "subscriptions": {
                name: sub.to_dict() for name, sub in self.subscriptions.items()
            },
            "formulas": [f.to_dict() for f in self.formulas],
            "conditionalFormats": self.conditional_formats,
            "annotations": self.annotations,
            "slicers": self.slicers,
            "title": self.title,
            "chartVersion": self.chart_version,
            "charts": self.charts,
            "allowTableDrill": self.allow_table_drill,
            "segments": self.segments,
            "inputTable": self.input_table,
        }
        if self.description is not None:
            definition["description"] = self.description
        if self.modified is not None:
            definition["modified"] = self.modified

        return {
            "definition": definition,
            "columns": [c.to_dict() for c in self.columns_schema],
        }

    @property
    def definition(self) -> dict[str, Any]:
        """The inner ``definition`` dict of the create/GET envelope."""
        return self.to_dict()["definition"]

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> KpiDefinition:
        """Build a KpiDefinition from the kpi definition API response.

        Args:
            obj: Full API response dict (includes top-level 'definition' and 'columns')
        """
        definition = obj.get("definition", obj)

        # Parse subscriptions
        subscriptions = {
            name: Subscription.from_dict(sub_data)
            for name, sub_data in definition.get("subscriptions", {}).items()
            if isinstance(sub_data, dict)
        }

        # Parse formulas
        formulas = [Formula.from_dict(f) for f in definition.get("formulas", [])]

        # Parse column schema (top-level 'columns' in API response)
        columns_schema = [ColumnSchema.from_dict(c) for c in obj.get("columns", [])]

        return cls(
            subscriptions=subscriptions,
            formulas=formulas,
            charts=definition.get("charts", {}),
            segments=definition.get("segments", {}),
            conditional_formats=definition.get("conditionalFormats", []),
            annotations=definition.get("annotations", []),
            slicers=definition.get("slicers", []),
            title=definition.get("title"),
            description=definition.get("description"),
            chart_version=definition.get("chartVersion"),
            allow_table_drill=definition.get("allowTableDrill", False),
            input_table=definition.get("inputTable", False),
            modified=definition.get("modified"),
            columns_schema=columns_schema,
        )
