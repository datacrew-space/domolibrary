"""Unit tests for OSI converter export_to_file methods."""

from __future__ import annotations

import json
import os

import pytest
import yaml

from domolibrary.classes.DomoDataset.data_model_definition import (
    DataModelColumn,
    DataModelObject,
    DataModelRelationship,
    DataModelTemplate,
)
from domolibrary.integrations.osi.data_model_converter import DataModelConverter


def _build_simple_template():
    orders_obj = DataModelObject(
        name="orders",
        datasource_id="ds-orders",
        columns=[
            DataModelColumn(name="order_id", type="STRING"),
            DataModelColumn(name="customer_id", type="STRING"),
            DataModelColumn(name="amount", type="DOUBLE"),
        ],
    )
    customers_obj = DataModelObject(
        name="customers",
        datasource_id="ds-customers",
        columns=[
            DataModelColumn(name="id", type="STRING"),
            DataModelColumn(name="name", type="STRING"),
        ],
    )
    rel = DataModelRelationship(
        left="orders",
        right="customers",
        cardinality="many_to_one",
        join_type="INNER",
        left_keys=["customer_id"],
        right_keys=["id"],
    )
    return DataModelTemplate(
        name="test_model",
        data_source_id="dm-test",
        objects={"orders": orders_obj, "customers": customers_obj},
        relationships=[rel],
    )


@pytest.mark.unit
def test_export_to_yaml(tmp_path):
    """export_to_file() writes valid YAML by default."""
    template = _build_simple_template()
    models = DataModelConverter().convert(template, {})

    output_path = str(tmp_path / "test_osi.yaml")
    DataModelConverter().export_to_file(models, output_path)

    assert os.path.exists(output_path)
    with open(output_path) as f:
        data = yaml.safe_load(f)

    assert isinstance(data, list)
    assert len(data) == 2
    # Each model dict should have expected keys
    for item in data:
        assert "name" in item
        assert "source_dataset_id" in item
        assert "custom_extensions" in item


@pytest.mark.unit
def test_export_to_json(tmp_path):
    """export_to_file() with format='json' writes valid JSON."""
    template = _build_simple_template()
    models = DataModelConverter().convert(template, {})

    output_path = str(tmp_path / "test_osi.json")
    DataModelConverter().export_to_file(models, output_path, format="json")

    assert os.path.exists(output_path)
    with open(output_path) as f:
        data = json.load(f)

    assert isinstance(data, list)
    assert len(data) == 2
    for item in data:
        assert "name" in item
        assert "source_dataset_id" in item


@pytest.mark.unit
def test_export_yaml_has_vendor_extension(tmp_path):
    """Exported YAML includes DOMO vendor extension block."""
    template = _build_simple_template()
    models = DataModelConverter().convert(template, {})

    output_path = str(tmp_path / "osi_ext.yaml")
    DataModelConverter().export_to_file(models, output_path)

    with open(output_path) as f:
        data = yaml.safe_load(f)

    for item in data:
        exts = item.get("custom_extensions", [])
        assert len(exts) == 1
        assert exts[0]["vendor_name"] == "DOMO"
