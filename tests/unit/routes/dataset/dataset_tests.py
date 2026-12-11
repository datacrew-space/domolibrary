r"""
Test file for dataset routes.
Tests dataset query, schema retrieval, and schema alteration functionality.
"""

from __future__ import annotations

import os

import pandas as pd
import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.base.exceptions import DomoError
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import datacenter as datacenter_routes
from domolibrary.routes import dataset as dataset_routes

load_dotenv()

# Setup authentication for tests
token_auth = dmda.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.asyncio
async def test_search_datasets_with_data_provider_type(monkeypatch):
    """Test dataset search forwards a data provider filter to datacenter search."""
    captured_kwargs = {}

    async def fake_search_datacenter(**kwargs):
        captured_kwargs.update(kwargs)
        return ResponseGetData(status=200, response=[], is_success=True)

    monkeypatch.setattr(datacenter_routes, "search_datacenter", fake_search_datacenter)

    res = await dataset_routes.search_datasets(
        auth=token_auth,
        data_provider_type="DomoStats",
    )

    assert res.is_success
    assert captured_kwargs["body"]["queryProfile"] == "DATA_CENTER"
    assert captured_kwargs["body"]["filters"] == [
        {
            "filterType": "term",
            "field": "dataprovidername_facet",
            "value": "DomoStats",
            "name": "DomoStats",
            "not": False,
        }
    ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token authentication and who_am_i."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    user_res = await token_auth.who_am_i()
    assert user_res.is_success
    assert "id" in user_res.response


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test querying a dataset."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    dataset_id = os.environ.get("DATASET_ID_1")
    if not dataset_id:
        pytest.skip("DATASET_ID_1 not set in environment")

    sql = "SELECT * FROM TABLE LIMIT 10"

    res = await dataset_routes.query_dataset_private(
        dataset_id=dataset_id,
        auth=token_auth,
        sql=sql,
        skip=0,
        maximum=10,
        loop_until_end=False,
        debug_api=False,
        timeout_seconds=30,
    )

    assert res.is_success
    assert isinstance(res.response, list)

    # Create DataFrame from response
    df = pd.DataFrame(res.response)
    assert len(df) >= 0  # May be empty, that's okay


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test getting and altering dataset schema."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    dataset_id = os.environ.get("DATASET_ID_1")
    if not dataset_id:
        pytest.skip("DATASET_ID_1 not set in environment")

    # Get schema
    schema_res = await dataset_routes.get_schema(dataset_id=dataset_id, auth=token_auth)

    assert schema_res.is_success
    assert "tables" in schema_res.response

    if not schema_res.response.get("tables"):
        pytest.skip("No tables found in schema")

    schema_obj = schema_res.response["tables"][0]

    # Alter schema (may fail if no permissions or invalid schema)
    try:
        alter_res = await dataset_routes.alter_schema(
            dataset_id=dataset_id, auth=token_auth, schema_obj=schema_obj
        )
        assert alter_res.is_success
    except DomoError as e:
        pytest.skip(f"Schema alteration test skipped: {e}")

    # Note: Must index dataset after alter schema
    # await dataset_routes.index_dataset(
    #     dataset_id=dataset_id,
    #     auth=token_auth
    # )
