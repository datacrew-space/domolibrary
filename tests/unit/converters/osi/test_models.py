"""Unit tests for OSI semantic layer model dataclasses."""

import pytest

from domolibrary.integrations.osi.models import (
    OsiDimension,
    OsiEntity,
    OsiMetric,
    OsiRelationship,
    OsiSemanticModel,
)


@pytest.mark.unit
def test_osi_semantic_model_to_dict():
    """to_dict() includes all expected top-level keys."""
    entity = OsiEntity(name="customer_id", type="primary")
    dim = OsiDimension(name="region", type="categorical")
    metric = OsiMetric(name="total_revenue", expression="SUM(revenue)")
    rel = OsiRelationship(
        from_model="orders",
        to_model="customers",
        from_field="customer_id",
        to_field="id",
        join_type="INNER",
        cardinality="many_to_one",
    )
    model = OsiSemanticModel(
        name="orders",
        source_dataset_id="ds-orders-123",
        description="Order fact table",
        entities=[entity],
        dimensions=[dim],
        metrics=[metric],
        relationships=[rel],
    )

    result = model.to_dict()

    assert result["name"] == "orders"
    assert result["source_dataset_id"] == "ds-orders-123"
    assert result["description"] == "Order fact table"
    assert len(result["entities"]) == 1
    assert len(result["dimensions"]) == 1
    assert len(result["metrics"]) == 1
    assert len(result["relationships"]) == 1
    assert "custom_extensions" in result


@pytest.mark.unit
def test_domo_vendor_extension_present():
    """to_dict() always includes a DOMO vendor extension block."""
    model = OsiSemanticModel(
        name="test",
        source_dataset_id="ds-1",
        domo_extensions={"dataset_id": "ds-1", "agent_enabled": True},
    )
    result = model.to_dict()

    assert "custom_extensions" in result
    assert isinstance(result["custom_extensions"], list)
    assert len(result["custom_extensions"]) == 1
    ext = result["custom_extensions"][0]
    assert ext["vendor_name"] == "DOMO"
    assert "data" in ext
    assert ext["data"]["dataset_id"] == "ds-1"
    assert ext["data"]["agent_enabled"] is True


@pytest.mark.unit
def test_domo_vendor_extension_empty_when_no_domo_extensions():
    """DOMO vendor extension block is present even with empty domo_extensions."""
    model = OsiSemanticModel(name="test", source_dataset_id="ds-1")
    result = model.to_dict()
    exts = result["custom_extensions"]
    assert len(exts) == 1
    assert exts[0]["vendor_name"] == "DOMO"
    assert exts[0]["data"] == {}


@pytest.mark.unit
def test_osi_relationship_no_cardinality():
    """OsiRelationship with cardinality=None serializes without cardinality key."""
    rel = OsiRelationship(
        from_model="orders",
        to_model="customers",
        from_field="customer_id",
        to_field="id",
        join_type="LEFT",
        cardinality=None,
    )
    result = rel.to_dict()

    assert result["from_model"] == "orders"
    assert result["to_model"] == "customers"
    assert result["from_field"] == "customer_id"
    assert result["to_field"] == "id"
    assert result["join_type"] == "LEFT"
    assert "cardinality" not in result


@pytest.mark.unit
def test_osi_relationship_with_cardinality():
    """OsiRelationship with cardinality includes the key."""
    rel = OsiRelationship(
        from_model="orders",
        to_model="customers",
        from_field="customer_id",
        to_field="id",
        join_type="INNER",
        cardinality="many_to_one",
    )
    result = rel.to_dict()
    assert result["cardinality"] == "many_to_one"


@pytest.mark.unit
def test_osi_entity_to_dict():
    """OsiEntity.to_dict() includes name, type, and custom_extensions."""
    entity = OsiEntity(
        name="order_id",
        type="primary",
        domo_extensions={"source": "orders_table"},
    )
    result = entity.to_dict()
    assert result["name"] == "order_id"
    assert result["type"] == "primary"
    assert "custom_extensions" in result
    assert result["custom_extensions"][0]["vendor_name"] == "DOMO"
    assert result["custom_extensions"][0]["data"]["source"] == "orders_table"


@pytest.mark.unit
def test_osi_dimension_to_dict():
    """OsiDimension.to_dict() includes all fields."""
    dim = OsiDimension(
        name="region",
        type="categorical",
        description="Geographic region",
        synonyms=["area", "territory"],
        domo_extensions={"sub_type": "DIMENSION"},
    )
    result = dim.to_dict()
    assert result["name"] == "region"
    assert result["type"] == "categorical"
    assert result["description"] == "Geographic region"
    assert result["synonyms"] == ["area", "territory"]
    assert result["custom_extensions"][0]["data"]["sub_type"] == "DIMENSION"


@pytest.mark.unit
def test_osi_metric_to_dict():
    """OsiMetric.to_dict() matches the OSI spec's metrics[] shape: name,
    expression.dialects[], datatype, description, custom_extensions — no
    top-level 'aggregation' or 'data_type' (not real OSI fields; see
    core-spec/spec.yaml at open-semantic-interchange/OSI)."""
    metric = OsiMetric(
        name="total_revenue",
        expression="SUM(revenue)",
        datatype="DOUBLE",
        description="Total revenue",
    )
    result = metric.to_dict()
    assert result["name"] == "total_revenue"
    assert result["expression"] == {
        "dialects": [{"dialect": "ANSI_SQL", "expression": "SUM(revenue)"}]
    }
    assert result["datatype"] == "DOUBLE"
    assert result["description"] == "Total revenue"
    assert "aggregation" not in result
    assert "data_type" not in result
