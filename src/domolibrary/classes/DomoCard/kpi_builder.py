"""Builder API for constructing Domo KPI card definitions from scratch.

This is the WRITE-side counterpart to [`kpi_definition`][] (the READ/parse
side).  It mirrors the Magic ETL "action" registry pattern
(``DomoDataflow/action/base.py``): a registry keyed by a friendly chart-type
name, a ``@register_card_type`` decorator, a polymorphic base builder, and
concrete per-chart-type subclasses.

Each builder accepts high-level parameters (dataset, title, measure, dimension,
...) and produces a fully-typed [`KpiDefinition`][].  Calling
``.to_dict()`` on that result yields the create/definition envelope.

Usage::

    from domolibrary.classes.DomoCard.kpi_builder import build_kpi_card_definition

    envelope = build_kpi_card_definition(
        "bar",
        dataset_id="c29934de-1a17-45ee-b70a-5980a147f99a",
        title="Access by Object Type",
        dimension_column="Object_Type",
        measure_column="Event_ID",
        aggregation="COUNT",
    )
    # envelope == {"definition": {...}, "columns": []}
    inner_definition = envelope["definition"]

Note on ``dataset_id``: the create/definition envelope produced here does NOT
embed the dataset id (Domo binds the dataset elsewhere on create — see the
module ``__doc__`` and the returned builder's ``dataset_id`` attribute).  The
id is retained on the builder so a caller/route can bind it at POST time.
"""

from __future__ import annotations

__all__ = [
    "BarCardBuilder",
    "ComboCardBuilder",
    "DonutCardBuilder",
    "FunnelCardBuilder",
    "GaugeCardBuilder",
    "GroupedBarCardBuilder",
    "HeatmapCardBuilder",
    "HorizontalBarCardBuilder",
    "HorizontalGroupedBarCardBuilder",
    "HorizontalStackedBarCardBuilder",
    "KpiCardBuilder",
    "LineCardBuilder",
    "ParetoCardBuilder",
    "PieCardBuilder",
    "SingleValueCardBuilder",
    "StackedBarCardBuilder",
    "TableCardBuilder",
    "TreemapCardBuilder",
    "TrendlineCardBuilder",
    "WaterfallCardBuilder",
    "build_formula",
    "build_kpi_card_definition",
    "build_persisted_formula",
    "card_type_map",
    "get_card_builder_class",
    "get_experimental_card_types",
    "get_registered_card_types",
    "register_card_type",
]

import re
import uuid
from dataclasses import dataclass, field
from typing import Any, ClassVar

from .kpi_definition import (
    ColumnMapping,
    ColumnRef,
    Filter,
    Formula,
    GroupByColumn,
    KpiDefinition,
    SortColumn,
    Subscription,
)

_BACKTICK_COL = re.compile(r"`[^`]+`")


def build_formula(name: str, expression: str, data_type: str = "DECIMAL") -> Formula:
    """Build a **card-level** beast mode [`Formula`][] from a name + expression.

    This produces a formula embedded in a *single card's* definition (a
    ``calculation_<uuid>`` reference). It is not persisted on the dataset and is
    not reusable across cards — use it for one-off, card-specific calculations.

    For a **reusable, governed** metric that many cards reference (and that
    appears in Domo's beast-mode catalog), create a *dataset-level* beast mode
    instead via [`DomoBeastMode.create`][domolibrary.classes.DomoBeastMode.core.DomoBeastMode.create].

    The ``expression`` is Domo Beast Mode SQL with dataset columns wrapped in
    backticks, e.g. ``"SUM(`SalesAmount`) - SUM(`TotalProductCost`)"``.
    ``columnPositions`` are derived from the backticked tokens.

    Args:
        name: Display name of the beast mode.
        expression: Beast Mode SQL (columns in backticks).
        data_type: Output data type (e.g. ``"DECIMAL"``, ``"LONG"``).
    """
    positions = [
        ColumnRef(column_name=m.group(0), column_position=m.start())
        for m in _BACKTICK_COL.finditer(expression)
    ]
    return Formula(
        id=f"calculation_{uuid.uuid4()}",
        name=name,
        formula=expression,
        status="VALID",
        data_type=data_type,
        column_positions=positions,
        variable=False,
        persisted_on_data_source=False,
        is_aggregatable=False,
    )


def build_persisted_formula(
    legacy_id: str,
    template_id: int,
    name: str,
    expression: str,
    data_type: str = "DECIMAL",
) -> Formula:
    """Build a reference to an existing **dataset-level** beast mode.

    Unlike [`build_formula`][] (which mints a fresh card-only formula), this
    references a beast mode already persisted on the dataset: it reuses the beast
    mode's ``legacy_id`` (``calculation_<uuid>``) as the formula id, sets
    ``persistedOnDataSource=True`` and the ``templateId`` linking back to the
    dataset template. Referencing by ``legacy_id`` (not display name) is what
    keeps cards working when a beast mode is renamed.

    Args:
        legacy_id: The beast mode's ``legacyId`` (``calculation_<uuid>``).
        template_id: The dataset template id (integer) of the beast mode.
        name: Display name (informational; the link is via legacy_id/template_id).
        expression: The beast mode's SQL expression (Domo stores a copy on the card).
        data_type: Result data type.
    """
    positions = [
        ColumnRef(column_name=m.group(0), column_position=m.start())
        for m in _BACKTICK_COL.finditer(expression)
    ]
    return Formula(
        id=legacy_id,
        name=name,
        formula=expression,
        status="VALID",
        data_type=data_type,
        column_positions=positions,
        variable=False,
        persisted_on_data_source=True,
        template_id=template_id,
        is_aggregatable=False,
    )


# ---------------------------------------------------------------------------
# Registry and decorator (mirrors DomoDataflow/action/base.py)
# ---------------------------------------------------------------------------

# friendly name (e.g. "bar") -> builder class
_CARD_BUILDER_REGISTRY: dict[str, type[KpiCardBuilder]] = {}
# friendly name -> Domo chartType string (e.g. "badge_vert_bar")
_CARD_CHART_TYPE_MAP: dict[str, str] = {}


def register_card_type(friendly_name: str, chart_type: str):
    """Decorator registering a [`KpiCardBuilder`][] subclass.

    Args:
        friendly_name: Human-friendly key (e.g. ``"bar"``, ``"single_value"``).
        chart_type: Domo ``chartType`` string (e.g. ``"badge_vert_bar"``).
    """

    def decorator(cls: type[KpiCardBuilder]) -> type[KpiCardBuilder]:
        cls.friendly_name = friendly_name
        cls.chart_type = chart_type
        _CARD_BUILDER_REGISTRY[friendly_name] = cls
        _CARD_CHART_TYPE_MAP[friendly_name] = chart_type
        return cls

    return decorator


def get_card_builder_class(friendly_name: str) -> type[KpiCardBuilder]:
    """Return the builder class registered for a friendly chart-type name.

    Raises:
        ValueError: If the friendly name is not registered.
    """
    cls = _CARD_BUILDER_REGISTRY.get(friendly_name)
    if cls is None:
        known = ", ".join(sorted(_CARD_BUILDER_REGISTRY))
        raise ValueError(
            f"Unknown card chart type '{friendly_name}'. Registered: {known}"
        )
    return cls


def get_registered_card_types() -> list[str]:
    """Return all registered friendly chart-type names."""
    return sorted(_CARD_BUILDER_REGISTRY)


def get_experimental_card_types() -> list[str]:
    """Return friendly names whose Domo chartType is unverified (experimental).

    These builders emit a chartType string that has not been confirmed against
    a real card on a live instance; creating them may fail or render empty.
    """
    return sorted(
        name
        for name, cls in _CARD_BUILDER_REGISTRY.items()
        if getattr(cls, "experimental", False)
    )


def card_type_map() -> dict[str, str]:
    """Return the friendly-name -> Domo-chartType mapping."""
    return dict(_CARD_CHART_TYPE_MAP)


# ---------------------------------------------------------------------------
# Base builder
# ---------------------------------------------------------------------------


@dataclass
class KpiCardBuilder:
    """Base builder for a Domo KPI card definition.

    Subclasses register themselves with [`register_card_type`][], which sets
    the ``friendly_name`` and ``chart_type`` class attributes.  Behavioural
    flags (``requires_dimension``, ``supports_series``, ``is_single_value``)
    control how the ``main`` subscription is assembled.

    Attributes:
        dataset_id: Source dataset id.  Retained for the caller to bind at POST
            time; NOT embedded in the emitted definition.
        title: Card title.
        measure_column: The VALUE column (aggregated numeric measure).
        aggregation: Aggregation applied to ``measure_column`` (e.g. "SUM").
        dimension_column: The ITEM / primary groupBy column.
        series_column: Optional SERIES / secondary grouping column.
        filters: Optional filters (raw dicts or [`Filter`][] instances).
        order_by: Optional sorts (raw dicts or [`SortColumn`][] instances).
        overrides: Chart overrides (e.g. ``title_x``, ``title_y``, ``footer``).
        description: Optional card description.
        allow_table_drill: Whether table drill is allowed (default True).
    """

    # Set by @register_card_type on each concrete subclass (class-level, not
    # instance fields, so subclass/decorator overrides take effect).
    friendly_name: ClassVar[str] = ""
    chart_type: ClassVar[str] = ""

    # Behavioural flags (overridden per subclass).
    requires_dimension: ClassVar[bool] = True
    supports_series: ClassVar[bool] = False
    is_single_value: ClassVar[bool] = False
    # True when this builder's Domo ``chartType`` string has NOT been confirmed
    # against a real card on a live instance. Experimental types may be rejected
    # on create or render as an empty card; verify before relying on them.
    experimental: ClassVar[bool] = False
    # Transient: id of the beast-mode formula built for measure_formula (set in
    # build()). ClassVar default so _measure_mapping can read it before build().
    _formula_id: ClassVar[str | None] = None

    dataset_id: str = ""
    title: str = ""
    measure_column: str | None = None
    aggregation: str = "SUM"
    # Card-level beast-mode measure instead of a plain column. Shape:
    # {"name": str, "formula": "<Beast Mode SQL with `backticked` columns>",
    #  "data_type": "DECIMAL"}. When set, it takes precedence over measure_column.
    measure_formula: dict[str, Any] | None = None
    # Reference to an existing *dataset-level* beast mode (define once, reuse).
    # Shape: {"legacy_id": "calculation_<uuid>", "template_id": int,
    #  "name": str, "expression": str, "data_type": "DECIMAL"}.
    # See DomoBeastMode.to_measure_ref(). Takes precedence over measure_formula.
    measure_beastmode: dict[str, Any] | None = None
    dimension_column: str | None = None
    series_column: str | None = None
    filters: list[Any] = field(default_factory=list)
    order_by: list[Any] = field(default_factory=list)
    overrides: dict[str, Any] = field(default_factory=dict)
    description: str | None = None
    allow_table_drill: bool = True
    # Optional date grain for time-based aggregations (e.g. {"column": "Date", "dateTimeElement": "MONTH"})
    date_grain: dict[str, Any] | None = None
    # Optional big_number subscription for combo cards (summary number above the chart)
    big_number_column: str | None = None
    big_number_aggregation: str = "SUM"
    big_number_formula_id: str | None = None

    # -- assembly helpers ---------------------------------------------------

    def _measure_mapping(self, mapping: str = "VALUE") -> ColumnMapping:
        # A beast-mode measure is referenced by formula id (aggregation lives
        # inside the formula), otherwise it's a plain aggregated column.
        if self._formula_id is not None:
            return ColumnMapping(formula_id=self._formula_id, mapping=mapping)
        return ColumnMapping(
            column=self.measure_column,
            aggregation=self.aggregation,
            mapping=mapping,
        )

    def build_columns(self) -> list[ColumnMapping]:
        """Build the ``main`` subscription column mappings."""
        if self.is_single_value:
            return [self._measure_mapping("VALUE")]

        columns = [
            ColumnMapping(column=self.dimension_column, mapping="ITEM"),
            self._measure_mapping("VALUE"),
        ]
        if self.supports_series and self.series_column:
            columns.append(ColumnMapping(column=self.series_column, mapping="SERIES"))
        return columns

    def build_group_by(self) -> list[GroupByColumn]:
        """Build the ``main`` subscription groupBy columns."""
        if self.is_single_value or not self.dimension_column:
            return []
        groups = [GroupByColumn(column=self.dimension_column)]
        if self.supports_series and self.series_column:
            groups.append(GroupByColumn(column=self.series_column))
        return groups

    def _coerce_filters(self) -> list[Filter]:
        out: list[Filter] = []
        for f in self.filters:
            out.append(f if isinstance(f, Filter) else Filter.from_dict(f))
        return out

    def _coerce_order_by(self) -> list[SortColumn]:
        out: list[SortColumn] = []
        for o in self.order_by:
            out.append(o if isinstance(o, SortColumn) else SortColumn.from_dict(o))
        return out

    def _validate(self) -> None:
        if not (self.measure_column or self.measure_formula or self.measure_beastmode):
            raise ValueError(
                f"{self.friendly_name}: measure_column, measure_formula, or "
                "measure_beastmode is required"
            )
        if self.requires_dimension and not self.dimension_column:
            raise ValueError(
                f"{self.friendly_name}: dimension_column is required for this chart type"
            )

    # -- public API ---------------------------------------------------------

    def build(self) -> KpiDefinition:
        """Assemble and return a fully-typed [`KpiDefinition`][]."""
        self._validate()

        # Build the beast-mode measure (if any) before assembling columns so the
        # VALUE mapping can reference it by formula id.
        formulas: list[Formula] = []
        self._formula_id = None
        if self.measure_beastmode:
            ref = self.measure_beastmode
            fobj = build_persisted_formula(
                legacy_id=ref["legacy_id"],
                template_id=ref["template_id"],
                name=ref.get("name", ""),
                expression=ref["expression"],
                data_type=ref.get("data_type", "DECIMAL"),
            )
            self._formula_id = fobj.id
            formulas.append(fobj)
        elif self.measure_formula:
            fobj = build_formula(
                name=self.measure_formula["name"],
                expression=self.measure_formula["formula"],
                data_type=self.measure_formula.get("data_type", "DECIMAL"),
            )
            self._formula_id = fobj.id
            formulas.append(fobj)

        main_extras: dict[str, Any] = {}
        if self.date_grain:
            main_extras["dateGrain"] = self.date_grain

        main = Subscription(
            name="main",
            columns=self.build_columns(),
            filters=self._coerce_filters(),
            order_by=self._coerce_order_by(),
            group_by=self.build_group_by(),
            fiscal=False,
            projection=False,
            distinct=False,
            extras=main_extras,
        )

        subscriptions: dict[str, Subscription] = {"main": main}

        # Optional big_number subscription (combo cards: summary number above chart)
        if self.big_number_column or self.big_number_formula_id:
            bn_col: ColumnMapping
            if self.big_number_formula_id:
                bn_col = ColumnMapping(
                    formula_id=self.big_number_formula_id,
                    mapping="VALUE",
                )
            else:
                bn_col = ColumnMapping(
                    column=self.big_number_column,
                    aggregation=self.big_number_aggregation,
                    mapping="VALUE",
                )
            big_number = Subscription(
                name="big_number",
                columns=[bn_col],
                filters=self._coerce_filters(),
                order_by=[],
                group_by=[],
                fiscal=False,
                projection=False,
                distinct=False,
            )
            subscriptions["big_number"] = big_number

        charts = {
            "main": {
                "component": "main",
                "chartType": self.chart_type,
                "overrides": dict(self.overrides),
                "goal": None,
            }
        }

        return KpiDefinition(
            subscriptions=subscriptions,
            formulas=formulas,
            charts=charts,
            segments={"active": [], "definitions": []},
            conditional_formats=[],
            annotations=[],
            slicers=[],
            title=self.title,
            description=self.description,
            chart_version="12",
            allow_table_drill=self.allow_table_drill,
            input_table=False,
        )

    def to_dict(self) -> dict[str, Any]:
        """Build the card and return the full create/definition envelope."""
        return self.build().to_dict()


# ---------------------------------------------------------------------------
# Concrete builders
# ---------------------------------------------------------------------------


@register_card_type("single_value", "badge_singlevalue")
@dataclass
class SingleValueCardBuilder(KpiCardBuilder):
    """Single big-number card (no dimension)."""

    requires_dimension: ClassVar[bool] = False
    is_single_value: ClassVar[bool] = True


@register_card_type("bar", "badge_vert_bar")
@dataclass
class BarCardBuilder(KpiCardBuilder):
    """Vertical bar chart (dimension + measure)."""


@register_card_type("stacked_bar", "badge_vert_stackedbar")
@dataclass
class StackedBarCardBuilder(KpiCardBuilder):
    """Vertical stacked bar chart (dimension + measure + series)."""

    supports_series: ClassVar[bool] = True


@register_card_type("grouped_bar", "badge_vert_multibar")
@dataclass
class GroupedBarCardBuilder(KpiCardBuilder):
    """Vertical grouped/multi bar chart (dimension + measure + series)."""

    supports_series: ClassVar[bool] = True


@register_card_type("horizontal_bar", "badge_horiz_bar")
@dataclass
class HorizontalBarCardBuilder(KpiCardBuilder):
    """Horizontal bar chart (dimension + measure).

    Useful for P&L line items where account names are long and read better
    on the y-axis.
    """


@register_card_type("horizontal_stacked_bar", "badge_horiz_stackedbar")
@dataclass
class HorizontalStackedBarCardBuilder(KpiCardBuilder):
    """Horizontal stacked bar chart (dimension + measure + series).

    Useful for balance sheet composition (Assets/Liabilities/Equity stacked
    by account type).
    """

    supports_series: ClassVar[bool] = True


@register_card_type("horizontal_grouped_bar", "badge_horiz_multibar")
@dataclass
class HorizontalGroupedBarCardBuilder(KpiCardBuilder):
    """Horizontal grouped/multi bar chart (dimension + measure + series).
    EXPERIMENTAL: ``badge_horiz_multibar`` is unverified; the confirmed
    grouped-bar type is the vertical ``badge_vert_multibar`` (``grouped_bar``).

    Useful for Actual vs Budget comparisons by account category.
    """

    supports_series: ClassVar[bool] = True
    experimental: ClassVar[bool] = True


# NOTE: no pure "line" chartType was harvested. The closest harvested variants
# are ``badge_horiz_line_bar`` (line + bar combo), ``badge_rttrendline``,
# ``badge_symbolline`` and ``badge_two_trendline``. We map friendly "line" to
# ``badge_horiz_line_bar`` per the task guidance.
@register_card_type("line", "badge_horiz_line_bar")
@dataclass
class LineCardBuilder(KpiCardBuilder):
    """Line/line-bar combo chart (dimension + measure, optional series).

    Useful for trend over time (Revenue, Expenses, Net Income).
    """

    supports_series: ClassVar[bool] = True


@register_card_type("combo", "badge_horiz_line_bar")
@dataclass
class ComboCardBuilder(KpiCardBuilder):
    """Combo chart: bar + line on the same card (dimension + measure + series).

    Useful for showing amounts as bars and a ratio/trend as a line on the
    same chart (e.g. Revenue as bars + Margin % as a line).

    Set ``big_number_column`` to add a summary number above the chart.
    """

    supports_series: ClassVar[bool] = True


@register_card_type("pie", "badge_pie")
@dataclass
class PieCardBuilder(KpiCardBuilder):
    """Pie chart (dimension + measure).

    Useful for asset allocation, expense distribution, revenue mix.
    """


@register_card_type("donut", "badge_donut")
@dataclass
class DonutCardBuilder(KpiCardBuilder):
    """Donut chart (dimension + measure).

    Useful for revenue mix, cost structure visualization.
    """


@register_card_type("funnel", "badge_funnel")
@dataclass
class FunnelCardBuilder(KpiCardBuilder):
    """Funnel chart (dimension + measure). EXPERIMENTAL: ``badge_funnel`` is
    unverified against a live instance.

    Useful as a P&L waterfall alternative: Revenue -> COGS -> Gross Profit
    -> Operating Expenses -> Net Income. Each stage is a dimension value.
    """

    experimental: ClassVar[bool] = True


@register_card_type("gauge", "badge_filledgauge")
@dataclass
class GaugeCardBuilder(KpiCardBuilder):
    """Filled-gauge chart (single measure, no dimension).

    Useful for liquidity ratios (Current Ratio, Debt-to-Equity) and other
    single-value KPIs that benefit from a visual range indicator. Uses
    ``badge_filledgauge`` (a chartType confirmed present on live instances);
    ``badge_compgauge`` is the comparative-gauge alternative.
    """

    requires_dimension: ClassVar[bool] = False
    is_single_value: ClassVar[bool] = True


@register_card_type("waterfall", "badge_vert_bar")
@dataclass
class WaterfallCardBuilder(KpiCardBuilder):
    """Waterfall-style chart using vertical bar (dimension + measure).

    Domo does not expose a dedicated ``badge_waterfall`` chartType via the
    Content API.  This builder uses ``badge_vert_bar`` as the closest
    substitute — the card can be switched to waterfall display in the
    Domo UI after creation.  Each dimension value becomes a step in the
    P&L bridge (Revenue -> COGS -> Gross Profit -> Net Income).
    """


@register_card_type("pareto", "badge_pareto")
@dataclass
class ParetoCardBuilder(KpiCardBuilder):
    """Pareto chart (dimension + measure). EXPERIMENTAL: ``badge_pareto`` is
    unverified against a live instance.

    Shows the 80/20 rule — useful for identifying which accounts or cost
    categories drive the majority of revenue or expense.
    """

    experimental: ClassVar[bool] = True


@register_card_type("trendline", "badge_trendline")
@dataclass
class TrendlineCardBuilder(KpiCardBuilder):
    """Trend line chart (dimension + measure). EXPERIMENTAL: ``badge_trendline``
    is unverified; confirmed line-ish alternatives are ``badge_rttrendline``,
    ``badge_two_trendline`` and ``badge_symbolline``.

    Useful for showing financial trends over time (revenue growth, cost
    trends, margin trajectory).
    """

    experimental: ClassVar[bool] = True


@register_card_type("heatmap", "badge_heatmap")
@dataclass
class HeatmapCardBuilder(KpiCardBuilder):
    """Heatmap chart (dimension + measure + series).

    Useful for period-over-period comparison (e.g. monthly revenue by
    account type across years).
    """

    supports_series: ClassVar[bool] = True


@register_card_type("treemap", "badge_treemap")
@dataclass
class TreemapCardBuilder(KpiCardBuilder):
    """Treemap chart (dimension + measure + series). EXPERIMENTAL:
    ``badge_treemap`` is unverified; ``badge_sunburst`` is the confirmed
    hierarchical alternative.

    Useful for hierarchical financial data — shows account hierarchy as
    nested rectangles sized by amount.
    """

    supports_series: ClassVar[bool] = True
    experimental: ClassVar[bool] = True


@register_card_type("table", "badge_basic_table")
@dataclass
class TableCardBuilder(KpiCardBuilder):
    """Basic table card.

    A table lists one or more VALUE columns and does not require a dimension /
    groupBy.  The base ``build_columns`` emits an ITEM + VALUE pair; for a table
    we emit the measure as a plain VALUE column with no groupBy.
    """

    requires_dimension: ClassVar[bool] = False

    def build_columns(self) -> list[ColumnMapping]:
        columns: list[ColumnMapping] = []
        if self.dimension_column:
            columns.append(ColumnMapping(column=self.dimension_column, mapping="VALUE"))
        columns.append(self._measure_mapping("VALUE"))
        return columns

    def build_group_by(self) -> list[GroupByColumn]:
        return []


# ---------------------------------------------------------------------------
# Convenience factory
# ---------------------------------------------------------------------------


def build_kpi_card_definition(chart_type: str, **kwargs: Any) -> dict[str, Any]:
    """Build a card definition envelope for a friendly chart type.

    Args:
        chart_type: Friendly chart-type name (see [`get_registered_card_types`][]).
        **kwargs: Passed through to the [`KpiCardBuilder`][] subclass
            (``dataset_id``, ``title``, ``measure_column``, ``aggregation``,
            ``dimension_column``, ``series_column``, ``filters``, ``order_by``,
            ``overrides``, ``description``, ...).

    Returns:
        The full envelope ``{"definition": {...}, "columns": [...]}``.  The
        ready-to-send inner definition is available at ``result["definition"]``.
    """
    builder_cls = get_card_builder_class(chart_type)
    builder = builder_cls(**kwargs)
    return builder.to_dict()
