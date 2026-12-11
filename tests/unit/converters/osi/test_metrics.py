"""Unit tests for OSI metric derivation (Phase 1.5 — Beast Mode metrics).

Covers:
    - AI_Readiness_Column subType == 'METRIC' primary path
    - Beast Mode aggregated=True fallback path
    - The combination of both, and the case where AI Readiness is absent
    - functions -> DOMO custom_extensions["aggregation"] mapping for every case
      (sum, count, average, min, max, complex/multi-function expression
      fallback) — this is Domo-vendor data, not an OSI field
    - DOMO_BEAST_MODE() reference resolution, including the unresolvable case
"""

from __future__ import annotations

import pytest

from domolibrary.classes.DomoBeastMode.template_definition import BeastModeTemplate
from domolibrary.classes.DomoDataset.ai_readiness import AI_Readiness_Column
from domolibrary.classes.DomoDataset.data_model_definition import (
    DataModelColumn,
    DataModelObject,
    DataModelTemplate,
)
from domolibrary.integrations.osi.base_converter import (
    UnresolvedBeastModeReferenceError,
)
from domolibrary.integrations.osi.data_model_converter import DataModelConverter

# ---------------------------------------------------------------------------
# Fake helpers
# ---------------------------------------------------------------------------


def _fake_dataset(
    name: str = "orders",
    datasource_id: str = "ds-1",
    ai_readiness_columns: list[dict] | None = None,
):
    class FakeAIReadiness:
        def __init__(self, cols):
            self.columns = [AI_Readiness_Column.from_dict(c) for c in (cols or [])]
            self.unit_of_analysis = ""

    class FakeDataset:
        def __init__(self):
            self.id = datasource_id
            self.name = name
            self.AI_Readiness = (
                FakeAIReadiness(ai_readiness_columns)
                if ai_readiness_columns is not None
                else None
            )
            self.Schema = None

    return FakeDataset()


def _single_object_template(columns: list[DataModelColumn]) -> DataModelTemplate:
    obj = DataModelObject(name="orders", datasource_id="ds-orders", columns=columns)
    return DataModelTemplate(
        name="orders_model",
        data_source_id="dm-1",
        objects={"orders": obj},
        relationships=[],
    )


def _beastmode(
    id: int = 100,
    name: str = "Total Revenue",
    expression: str = "SUM(`amount`)",
    functions: list[str] | None = None,
    aggregated: bool = True,
    data_type: str | None = "DECIMAL",
) -> BeastModeTemplate:
    return BeastModeTemplate(
        id=id,
        name=name,
        expression=expression,
        legacy_id=f"calculation_{id}",
        data_type=data_type,
        aggregated=aggregated,
        functions=functions if functions is not None else ["SUM"],
    )


# ---------------------------------------------------------------------------
# functions -> aggregation mapping
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    "functions,expected",
    [
        (["SUM"], "sum"),
        (["COUNT"], "count"),
        (["AVG"], "average"),
        (["MIN"], "min"),
        (["MAX"], "max"),
    ],
)
def test_single_function_maps_to_aggregation(functions, expected):
    """A single recognized function maps to a DOMO aggregation label.

    COUNT maps to "count", not "count_distinct" — Domo's COUNT(x) counts
    non-null rows, it does not imply DISTINCT; whether the SQL underneath
    is COUNT(x) or COUNT(DISTINCT x) isn't knowable from the function name
    alone.
    """
    converter = DataModelConverter()
    assert converter._map_functions_to_aggregation(functions) == expected


@pytest.mark.unit
def test_multi_function_falls_back_to_expression():
    """Multiple functions -> no aggregation method; caller uses the expression."""
    converter = DataModelConverter()
    assert converter._map_functions_to_aggregation(["COUNT", "DOMO_OP_DIVIDE"]) is None


@pytest.mark.unit
def test_unrecognized_function_falls_back_to_expression():
    converter = DataModelConverter()
    assert converter._map_functions_to_aggregation(["MEDIAN"]) is None


@pytest.mark.unit
def test_no_functions_falls_back_to_expression():
    converter = DataModelConverter()
    assert converter._map_functions_to_aggregation([]) is None
    assert converter._map_functions_to_aggregation(None) is None


@pytest.mark.unit
@pytest.mark.parametrize(
    "functions,expected_agg",
    [
        (["SUM"], "sum"),
        (["COUNT"], "count"),
        (["AVG"], "average"),
        (["MIN"], "min"),
        (["MAX"], "max"),
        (["DOMO_OP_MULTIPLY", "COUNT", "SUM", "DOMO_OP_DIVIDE"], None),
    ],
)
def test_beastmode_metric_aggregation_end_to_end(functions, expected_agg):
    """DataModelConverter.convert() maps every aggregation case through a
    real Beast-Mode-linked metric, end to end. The mapped label lives in
    domo_extensions["aggregation"] — never a top-level OSI field."""
    template = _single_object_template([DataModelColumn(name="amount", type="DOUBLE")])
    datasets = {"ds-orders": _fake_dataset("Orders", "ds-orders")}
    bmt = _beastmode(functions=functions)

    result = DataModelConverter().convert(
        template, datasets, beastmodes={"ds-orders": [bmt]}
    )
    model = result[0]
    assert len(model.metrics) == 1
    metric = model.metrics[0]
    assert metric.domo_extensions.get("aggregation") == expected_agg
    assert metric.expression == bmt.expression
    assert not hasattr(metric, "aggregation")


# ---------------------------------------------------------------------------
# Primary path: AI_Readiness_Column.subType == 'METRIC'
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_ai_readiness_metric_subtype_primary_path():
    """A column flagged subType=='METRIC' in AI Readiness becomes an OsiMetric."""
    template = _single_object_template(
        [
            DataModelColumn(name="order_id", type="STRING"),
            DataModelColumn(name="amount", type="DOUBLE"),
        ]
    )
    datasets = {
        "ds-orders": _fake_dataset(
            "Orders",
            "ds-orders",
            ai_readiness_columns=[
                {
                    "name": "amount",
                    "subType": "METRIC",
                    "description": "Order amount",
                    "synonyms": ["revenue"],
                    "agentEnabled": True,
                }
            ],
        )
    }

    result = DataModelConverter().convert(template, datasets)
    model = result[0]

    metric_names = {m.name for m in model.metrics}
    assert "amount" in metric_names
    metric = next(m for m in model.metrics if m.name == "amount")
    assert metric.expression == "amount"
    assert metric.description == "Order amount"
    assert metric.domo_extensions["sub_type"] == "METRIC"
    assert metric.domo_extensions["agent_enabled"] is True
    # 'order_id' is not flagged as a metric
    assert "order_id" not in metric_names


@pytest.mark.unit
def test_ai_readiness_metric_default_aggregation_propagated():
    """AI Readiness' defaultAggregation (nested under subType) maps into
    OsiMetric.domo_extensions["aggregation"] — a DOMO vendor field, not OSI."""
    template = _single_object_template([DataModelColumn(name="amount", type="DOUBLE")])
    datasets = {
        "ds-orders": _fake_dataset(
            "Orders",
            "ds-orders",
            ai_readiness_columns=[
                {
                    "name": "amount",
                    "subType": {"type": "METRIC", "defaultAggregation": "SUM"},
                }
            ],
        )
    }

    result = DataModelConverter().convert(template, datasets)
    metric = result[0].metrics[0]
    assert metric.domo_extensions["aggregation"] == "sum"


# ---------------------------------------------------------------------------
# Fallback path: Beast Mode aggregated=True
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_beastmode_fallback_path_ai_readiness_absent():
    """Beast Mode metrics surface even when AI Readiness metadata is absent entirely."""
    template = _single_object_template(
        [DataModelColumn(name="order_id", type="STRING")]
    )
    # No ai_readiness_columns kwarg at all -> dataset.AI_Readiness is None
    datasets = {"ds-orders": _fake_dataset("Orders", "ds-orders")}
    bmt = _beastmode(
        id=200, name="Total Revenue", expression="SUM(`amount`)", functions=["SUM"]
    )

    result = DataModelConverter().convert(
        template, datasets, beastmodes={"ds-orders": [bmt]}
    )
    model = result[0]

    assert len(model.metrics) == 1
    metric = model.metrics[0]
    assert metric.name == "Total Revenue"
    assert metric.expression == "SUM(`amount`)"
    assert metric.domo_extensions["aggregation"] == "sum"
    assert metric.domo_extensions["beastmode_template_id"] == 200
    assert metric.domo_extensions["dataset_id"] == "ds-orders"
    assert metric.domo_extensions["legacy_id"] == "calculation_200"


@pytest.mark.unit
def test_beastmode_fallback_skips_non_aggregated():
    """A Beast Mode with aggregated=False is never converted to a metric."""
    template = _single_object_template(
        [DataModelColumn(name="order_id", type="STRING")]
    )
    datasets = {"ds-orders": _fake_dataset("Orders", "ds-orders")}
    bmt = _beastmode(id=201, name="Label", expression="'x'", aggregated=False)

    result = DataModelConverter().convert(
        template, datasets, beastmodes={"ds-orders": [bmt]}
    )
    assert result[0].metrics == []


@pytest.mark.unit
def test_beastmode_fallback_defers_to_ai_readiness_on_name_collision():
    """A Beast Mode metric sharing a name with an AI-Readiness metric is skipped."""
    template = _single_object_template([DataModelColumn(name="amount", type="DOUBLE")])
    datasets = {
        "ds-orders": _fake_dataset(
            "Orders",
            "ds-orders",
            ai_readiness_columns=[{"name": "amount", "subType": "METRIC"}],
        )
    }
    bmt = _beastmode(id=202, name="amount", expression="SUM(`amount`)")

    result = DataModelConverter().convert(
        template, datasets, beastmodes={"ds-orders": [bmt]}
    )
    # Only the AI-Readiness-derived metric survives, not a duplicate.
    assert len(result[0].metrics) == 1
    assert result[0].metrics[0].expression == "amount"


@pytest.mark.unit
def test_beastmode_domo_instance_recorded_when_provided():
    template = _single_object_template(
        [DataModelColumn(name="order_id", type="STRING")]
    )
    datasets = {"ds-orders": _fake_dataset("Orders", "ds-orders")}
    bmt = _beastmode(id=203)

    result = DataModelConverter().convert(
        template,
        datasets,
        beastmodes={"ds-orders": [bmt]},
        domo_instance="mycompany",
    )
    assert result[0].metrics[0].domo_extensions["instance"] == "mycompany"


@pytest.mark.unit
def test_beastmode_instance_omitted_when_not_provided():
    template = _single_object_template(
        [DataModelColumn(name="order_id", type="STRING")]
    )
    datasets = {"ds-orders": _fake_dataset("Orders", "ds-orders")}
    bmt = _beastmode(id=204)

    result = DataModelConverter().convert(
        template, datasets, beastmodes={"ds-orders": [bmt]}
    )
    assert "instance" not in result[0].metrics[0].domo_extensions


# ---------------------------------------------------------------------------
# DOMO_BEAST_MODE() reference resolution
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_beastmode_ref_resolved_expression_is_self_contained():
    """A resolved DOMO_BEAST_MODE() ref is inlined into the metric's expression."""
    inner = _beastmode(
        id=300, name="Net", expression="SUM(`net_amount`)", functions=["SUM"]
    )
    outer = _beastmode(
        id=301,
        name="Net Doubled",
        expression="DOMO_BEAST_MODE(300) * 2",
        functions=[],
        aggregated=True,
    )
    outer._resolved_refs = {300: inner}

    template = _single_object_template(
        [DataModelColumn(name="order_id", type="STRING")]
    )
    datasets = {"ds-orders": _fake_dataset("Orders", "ds-orders")}

    result = DataModelConverter().convert(
        template, datasets, beastmodes={"ds-orders": [outer]}
    )
    metric = result[0].metrics[0]
    assert "DOMO_BEAST_MODE(" not in metric.expression
    assert "SUM(`net_amount`)" in metric.expression


@pytest.mark.unit
def test_unresolved_beastmode_ref_raises():
    """An unresolved DOMO_BEAST_MODE() ref fails loudly instead of shipping
    a dangling reference."""
    outer = _beastmode(
        id=302,
        name="Net Doubled",
        expression="DOMO_BEAST_MODE(999) * 2",
        functions=[],
        aggregated=True,
    )
    # No resolution attempted -> _resolved_refs stays empty.

    template = _single_object_template(
        [DataModelColumn(name="order_id", type="STRING")]
    )
    datasets = {"ds-orders": _fake_dataset("Orders", "ds-orders")}

    with pytest.raises(UnresolvedBeastModeReferenceError):
        DataModelConverter().convert(
            template, datasets, beastmodes={"ds-orders": [outer]}
        )


@pytest.mark.unit
def test_partially_resolved_beastmode_ref_still_raises():
    """If only SOME refs resolved, the dangling one still trips the error."""
    inner = _beastmode(id=310, name="Net", expression="SUM(`net_amount`)")
    outer = _beastmode(
        id=311,
        name="Combo",
        expression="DOMO_BEAST_MODE(310) + DOMO_BEAST_MODE(999)",
        functions=[],
        aggregated=True,
    )
    outer._resolved_refs = {310: inner}  # 999 never resolved

    template = _single_object_template(
        [DataModelColumn(name="order_id", type="STRING")]
    )
    datasets = {"ds-orders": _fake_dataset("Orders", "ds-orders")}

    with pytest.raises(UnresolvedBeastModeReferenceError):
        DataModelConverter().convert(
            template, datasets, beastmodes={"ds-orders": [outer]}
        )
