"""Unit tests for DsvConverter — ViewDefinition → OSI semantic models."""

from __future__ import annotations

import pytest

from domolibrary.classes.DomoDataset.view_definition import (
    ViewDefinition,
    ViewFromItem,
    ViewJoin,
)
from domolibrary.integrations.osi.dsv_converter import DsvConverter
from domolibrary.integrations.osi.models import OsiSemanticModel

# ---------------------------------------------------------------------------
# Fake helpers
# ---------------------------------------------------------------------------


def _fake_dataset(
    name: str, datasource_id: str, schema_columns: list[dict] | None = None
):
    """Return a minimal fake DomoDataset-like object (no API calls)."""

    class FakeSchemaColumn:
        def __init__(self, col_dict):
            self.name = col_dict.get("name", "")
            self.type = col_dict.get("type", "STRING")

    class FakeSchema:
        def __init__(self, cols):
            self.columns = [FakeSchemaColumn(c) for c in (cols or [])]

    class FakeDataset:
        def __init__(self):
            self.id = datasource_id
            self.name = name
            self.AI_Readiness = None
            self.Schema = (
                FakeSchema(schema_columns) if schema_columns is not None else None
            )

    return FakeDataset()


def _build_view_definition() -> tuple[ViewDefinition, dict]:
    """Build a minimal ViewDefinition with base dataset + 2 joins."""
    from_item = ViewFromItem(dataset_id="ds-1", alias="orders")
    joins = [
        ViewJoin(
            dataset_id="ds-2",
            join_type="left",
            left_column="customer_id",
            right_column="id",
        ),
        ViewJoin(
            dataset_id="ds-3",
            join_type="inner",
            left_column="product_id",
            right_column="product_id",
        ),
    ]
    view_def = ViewDefinition(
        name="orders_view",
        data_source_id="dsv-999",
        from_item=from_item,
        joins=joins,
    )
    datasets = {
        "ds-1": _fake_dataset("Orders", "ds-1"),
        "ds-2": _fake_dataset("Customers", "ds-2"),
        "ds-3": _fake_dataset("Products", "ds-3"),
    }
    return view_def, datasets


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_dsv_converter_returns_list():
    """DsvConverter.convert() returns a list of OsiSemanticModel."""
    view_def, datasets = _build_view_definition()
    result = DsvConverter().convert(view_def, datasets)
    assert isinstance(result, list)
    assert all(isinstance(m, OsiSemanticModel) for m in result)


@pytest.mark.unit
def test_dsv_n_models():
    """N joins → N+1 OsiSemanticModels (base + each join target)."""
    view_def, datasets = _build_view_definition()
    result = DsvConverter().convert(view_def, datasets)
    # 2 joins → 3 models: base (ds-1) + ds-2 + ds-3
    assert len(result) == 3


@pytest.mark.unit
def test_dsv_entity_derivation():
    """Join columns appear as entities in the relevant models."""
    view_def, datasets = _build_view_definition()
    result = DsvConverter().convert(view_def, datasets)

    by_source_id = {m.source_dataset_id: m for m in result}
    base_model = by_source_id.get("ds-1")
    joined_model = by_source_id.get("ds-2")

    assert base_model is not None
    assert joined_model is not None

    base_entity_names = {e.name for e in base_model.entities}
    joined_entity_names = {e.name for e in joined_model.entities}

    # customer_id is a join key on the left (ds-1)
    assert "customer_id" in base_entity_names
    # id is a join key on the right (ds-2)
    assert "id" in joined_entity_names


@pytest.mark.unit
def test_dsv_relationship_no_cardinality():
    """OsiRelationship.cardinality is None for DSV joins (not available in schema)."""
    view_def, datasets = _build_view_definition()
    result = DsvConverter().convert(view_def, datasets)

    all_relationships = []
    for model in result:
        all_relationships.extend(model.relationships)

    assert len(all_relationships) > 0
    for rel in all_relationships:
        assert rel.cardinality is None


@pytest.mark.unit
def test_dsv_relationship_join_type_preserved():
    """Join type from ViewJoin is preserved verbatim in OsiRelationship."""
    view_def, datasets = _build_view_definition()
    result = DsvConverter().convert(view_def, datasets)

    all_relationships = []
    for model in result:
        all_relationships.extend(model.relationships)

    join_types = {r.join_type for r in all_relationships}
    # The view_def has "left" and "inner" — both must appear in output
    assert "left" in join_types, f"Expected 'left' in join types, got {join_types}"
    assert "inner" in join_types, f"Expected 'inner' in join types, got {join_types}"


@pytest.mark.unit
def test_dsv_join_key_entity_types():
    """Left-side join keys are primary entities; right-side keys are foreign."""
    view_def, datasets = _build_view_definition()
    result = DsvConverter().convert(view_def, datasets)

    by_source_id = {m.source_dataset_id: m for m in result}
    base_model = by_source_id["ds-1"]  # holds left-side keys
    joined_model = by_source_id["ds-2"]  # holds right-side keys

    base_entity_types = {e.name: e.type for e in base_model.entities}
    joined_entity_types = {e.name: e.type for e in joined_model.entities}

    # customer_id is the left-side (primary) join key on ds-1
    assert base_entity_types.get("customer_id") == "primary"
    # id is the right-side (foreign) join key on ds-2
    assert joined_entity_types.get("id") == "foreign"


@pytest.mark.unit
def test_dsv_base_model_has_dataset_name():
    """The base model uses the DomoDataset name when available."""
    view_def, datasets = _build_view_definition()
    result = DsvConverter().convert(view_def, datasets)

    by_source_id = {m.source_dataset_id: m for m in result}
    base_model = by_source_id.get("ds-1")
    assert base_model is not None
    assert base_model.name == "Orders"


@pytest.mark.unit
def test_dsv_with_schema_columns():
    """When dataset has Schema.columns, they are classified into entities/dimensions."""
    from_item = ViewFromItem(dataset_id="ds-a", alias="sales")
    joins = [
        ViewJoin(
            dataset_id="ds-b",
            join_type="left",
            left_column="sale_id",
            right_column="sale_id",
        ),
    ]
    view_def = ViewDefinition(
        name="sales_view",
        data_source_id="dsv-100",
        from_item=from_item,
        joins=joins,
    )
    datasets = {
        "ds-a": _fake_dataset(
            "Sales",
            "ds-a",
            schema_columns=[
                {"name": "sale_id", "type": "STRING"},
                {"name": "amount", "type": "DOUBLE"},
                {"name": "sale_date", "type": "DATE"},
            ],
        ),
        "ds-b": _fake_dataset("Ref", "ds-b"),
    }
    result = DsvConverter().convert(view_def, datasets)
    by_source_id = {m.source_dataset_id: m for m in result}
    sales_model = by_source_id["ds-a"]

    entity_names = {e.name for e in sales_model.entities}
    dim_names = {d.name for d in sales_model.dimensions}

    # sale_id is a join key → entity
    assert "sale_id" in entity_names
    # amount is not a join key → dimension
    assert "amount" in dim_names
    # sale_date is DATE → time dimension
    if "sale_date" in dim_names:
        dim_map = {d.name: d for d in sales_model.dimensions}
        assert dim_map["sale_date"].type == "time"
