"""Integration tests for dataset view schema retrieval."""

from __future__ import annotations

import pytest
import pytest_asyncio

from domolibrary.routes.dataset.dataset_views import get_dataset_view_schema_indexed

DATASET_VIEW_ID = "491079cb-cea7-40a8-b2d9-67b0c3f1c5f3"

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(scope="module")
async def dataset_view_schema(token_auth):
    response = await get_dataset_view_schema_indexed(
        auth=token_auth,
        dataset_id=DATASET_VIEW_ID,
        include_data_control_column_details=True,
    )
    print(f"Schema request returned status {response.status}")
    assert response.is_success
    assert isinstance(response.response, dict)
    return response.response


def test_schema_contains_expected_keys(dataset_view_schema):
    expected_keys = {
        "name",
        "tables",
        "select",
        "dataSourceId",
        "versionId",
        "viewTemplate",
        "dataControlDetails",
    }
    assert expected_keys.issubset(set(dataset_view_schema.keys()))


def test_schema_datasource_matches_view(dataset_view_schema):
    assert dataset_view_schema["dataSourceId"] == DATASET_VIEW_ID


def test_schema_has_tables(dataset_view_schema):
    tables = dataset_view_schema.get("tables", [])
    assert isinstance(tables, list) and tables


def test_schema_select_contains_columns(dataset_view_schema):
    select_clause = dataset_view_schema.get("select", [])
    assert select_clause, "Select clause should list projected columns"


def test_schema_data_control_details_present(dataset_view_schema):
    details = dataset_view_schema.get("dataControlDetails", {})
    assert isinstance(details, dict)
