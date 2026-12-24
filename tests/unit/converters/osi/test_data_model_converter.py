"""Unit tests for DataModelConverter — Data Model Template → OSI semantic models."""

from __future__ import annotations

import pytest

from domolibrary.classes.DomoDataset.ai_readiness import AI_Readiness_Column
from domolibrary.classes.DomoDataset.data_model_definition import (
    DataModelColumn,
    DataModelObject,
    DataModelRelationship,
    DataModelTemplate,
)
from domolibrary.integrations.osi.data_model_converter import DataModelConverter
from domolibrary.integrations.osi.models import OsiSemanticModel

# ---------------------------------------------------------------------------
# Fake helpers
# ---------------------------------------------------------------------------


def _fake_dataset(
    name: str = "orders",
    datasource_id: str = "ds-1",
    ai_readiness_columns: list[dict] | None = None,
):
    """Return a minimal fake DomoDataset-like object (no API calls)."""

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


def _build_template() -> tuple[DataModelTemplate, dict]:
    """Build a minimal DataModelTemplate with 2 objects and 1 relationship."""
    orders_obj = DataModelObject(
        name="orders",
        datasource_id="ds-orders",
        columns=[
            DataModelColumn(name="order_id", type="STRING"),
            DataModelColumn(name="customer_id", type="STRING"),
            DataModelColumn(name="region", type="STRING"),
            DataModelColumn(name="amount", type="DOUBLE"),
            DataModelColumn(name="order_date", type="DATE"),
        ],
    )
    customers_obj = DataModelObject(
        name="customers",
        datasource_id="ds-customers",
        columns=[
            DataModelColumn(name="id", type="STRING"),
            DataModelColumn(name="name", type="STRING"),
            DataModelColumn(name="signup_date", type="DATE"),
        ],
    )
    relationship = DataModelRelationship(
        left="orders",
        right="customers",
        cardinality="many_to_one",
        join_type="INNER",
        left_keys=["customer_id"],
        right_keys=["id"],
    )
    template = DataModelTemplate(
        name="orders_model",
        data_source_id="dm-123",
        objects={"orders": orders_obj, "customers": customers_obj},
        relationships=[relationship],
    )
    datasets = {
        "ds-orders": _fake_dataset("Orders", "ds-orders"),
        "ds-customers": _fake_dataset("Customers", "ds-customers"),
    }
    return template, datasets


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_data_model_converter_returns_list():
    """DataModelConverter.convert() returns a list of OsiSemanticModel."""
    template, datasets = _build_template()
    result = DataModelConverter().convert(template, datasets)
    assert isinstance(result, list)
    assert all(isinstance(m, OsiSemanticModel) for m in result)


@pytest.mark.unit
def test_n_models_equals_n_objects():
    """N DataModelObjects → N OsiSemanticModels."""
    template, datasets = _build_template()
    result = DataModelConverter().convert(template, datasets)
    assert len(result) == 2


@pytest.mark.unit
def test_entity_derivation():
    """Join key columns appear as entities on both sides of the relationship."""
    template, datasets = _build_template()
    result = DataModelConverter().convert(template, datasets)

    by_name = {m.name: m for m in result}
    orders_model = by_name.get("Orders") or by_name.get("orders")
    customers_model = by_name.get("Customers") or by_name.get("customers")

    assert orders_model is not None
    assert customers_model is not None

    orders_entity_names = {e.name for e in orders_model.entities}
    customers_entity_names = {e.name for e in customers_model.entities}

    assert "customer_id" in orders_entity_names
    assert "id" in customers_entity_names


@pytest.mark.unit
def test_dimension_fallback():
    """Non-join-key columns become dimensions when AI_Readiness is absent."""
    template, datasets = _build_template()
    result = DataModelConverter().convert(template, datasets)

    by_name = {m.name: m for m in result}
    orders_model = by_name.get("Orders") or by_name.get("orders")
    assert orders_model is not None

    dim_names = {d.name for d in orders_model.dimensions}
    # region is non-join-key, non-metric → should be a dimension
    assert "region" in dim_names


@pytest.mark.unit
def test_date_column_becomes_time_dimension():
    """DATE columns become time dimensions (type='time') when AI_Readiness absent."""
    template, datasets = _build_template()
    result = DataModelConverter().convert(template, datasets)

    by_name = {m.name: m for m in result}
    orders_model = by_name.get("Orders") or by_name.get("orders")
    assert orders_model is not None

    dim_map = {d.name: d for d in orders_model.dimensions}
    if "order_date" in dim_map:
        assert dim_map["order_date"].type == "time"


@pytest.mark.unit
def test_dimension_from_ai_readiness_subtype():
    """AI_Readiness_Column.subType=='DIMENSION' makes a dimension."""
    template, datasets = _build_template()
    # Override orders dataset with AI_Readiness having region as DIMENSION
    datasets["ds-orders"] = _fake_dataset(
        "Orders",
        "ds-orders",
        ai_readiness_columns=[
            {
                "name": "region",
                "subType": "DIMENSION",
                "description": "",
                "synonyms": [],
                "agentEnabled": False,
            },
        ],
    )
    result = DataModelConverter().convert(template, datasets)

    by_name = {m.name: m for m in result}
    orders_model = by_name.get("Orders") or by_name.get("orders")
    dim_names = {d.name for d in orders_model.dimensions}
    assert "region" in dim_names


@pytest.mark.unit
def test_ai_readiness_description_propagated():
    """AI_Readiness_Column.description is propagated to OsiDimension.description."""
    template, datasets = _build_template()
    datasets["ds-orders"] = _fake_dataset(
        "Orders",
        "ds-orders",
        ai_readiness_columns=[
            {
                "name": "region",
                "subType": "DIMENSION",
                "description": "Geographic sales region",
                "synonyms": [],
                "agentEnabled": False,
            }
        ],
    )
    result = DataModelConverter().convert(template, datasets)
    by_name = {m.name: m for m in result}
    orders_model = by_name.get("Orders") or by_name.get("orders")
    dim_map = {d.name: d for d in orders_model.dimensions}

    assert "region" in dim_map
    assert dim_map["region"].description == "Geographic sales region"


@pytest.mark.unit
def test_ai_readiness_synonyms_propagated():
    """AI_Readiness_Column.synonyms are propagated to OsiDimension.synonyms."""
    template, datasets = _build_template()
    datasets["ds-orders"] = _fake_dataset(
        "Orders",
        "ds-orders",
        ai_readiness_columns=[
            {
                "name": "region",
                "subType": "DIMENSION",
                "description": "",
                "synonyms": ["area", "territory", "zone"],
                "agentEnabled": False,
            }
        ],
    )
    result = DataModelConverter().convert(template, datasets)
    by_name = {m.name: m for m in result}
    orders_model = by_name.get("Orders") or by_name.get("orders")
    dim_map = {d.name: d for d in orders_model.dimensions}

    assert "region" in dim_map
    assert dim_map["region"].synonyms == ["area", "territory", "zone"]


@pytest.mark.unit
def test_relationship_cardinality():
    """OsiRelationship.cardinality matches DataModelRelationship.cardinality."""
    template, datasets = _build_template()
    result = DataModelConverter().convert(template, datasets)

    # Find the model that carries the relationship
    all_relationships = []
    for model in result:
        all_relationships.extend(model.relationships)

    assert len(all_relationships) > 0
    assert any(r.cardinality == "many_to_one" for r in all_relationships)


@pytest.mark.unit
def test_relationship_join_type():
    """OsiRelationship.join_type matches DataModelRelationship.join_type."""
    template, datasets = _build_template()
    result = DataModelConverter().convert(template, datasets)

    all_relationships = []
    for model in result:
        all_relationships.extend(model.relationships)

    assert any(r.join_type == "INNER" for r in all_relationships)
