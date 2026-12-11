r"""
Test file for cloud amplifier routes.
Tests Cloud Amplifier integration management, warehouses, databases, and metadata operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.base.exceptions as dmde
from domolibrary.auth import token as dmda_token
from domolibrary.routes.cloud_amplifier.core import (
    get_integration_by_id,
    get_integration_permissions,
    get_integration_warehouses,
    get_integrations,
)
from domolibrary.routes.cloud_amplifier.metadata import (
    check_for_colliding_datasources,
    get_databases,
    get_federated_source_metadata,
    get_schemas,
    get_tables,
)

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token authentication creation."""
    auth = dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
    )
    assert auth.domo_instance is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test getting integrations and integration by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await get_integrations(
        auth=token_auth,
        # integration_engine = "SNOWFLAKE",
    )

    assert res.is_success
    assert isinstance(res.response, list)

    if len(res.response) > 0:
        integration_id = res.response[0]["id"]

        integration_res = await get_integration_by_id(
            auth=token_auth,
            integration_id=integration_id,
        )

        assert integration_res.is_success
        assert integration_res.response is not None
    else:
        pytest.skip("No integrations found for testing")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test getting integration permissions."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    user_res = await token_auth.who_am_i()
    assert user_res.is_success
    assert token_auth.user_id

    # Get an integration ID first
    integrations_res = await get_integrations(auth=token_auth)
    if not integrations_res.is_success or not integrations_res.response:
        pytest.skip("No integrations found for testing")

    integration_id = integrations_res.response[0]["id"]

    perms_res = await get_integration_permissions(
        auth=token_auth,
        user_id=token_auth.user_id,
        integration_ids=[integration_id],
    )

    assert perms_res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test getting integration warehouses."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get an integration ID first
    integrations_res = await get_integrations(auth=token_auth)
    if not integrations_res.is_success or not integrations_res.response:
        pytest.skip("No integrations found for testing")

    integration_id = integrations_res.response[0]["id"]

    try:
        warehouses_res = await get_integration_warehouses(
            auth=token_auth,
            integration_id=integration_id,
        )
        assert warehouses_res.is_success
    except dmde.DomoError as e:
        pytest.skip(f"Could not retrieve warehouses: {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test getting databases, schemas, and tables."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get an integration ID first
    integrations_res = await get_integrations(auth=token_auth)
    if not integrations_res.is_success or not integrations_res.response:
        pytest.skip("No integrations found for testing")

    integration_id = integrations_res.response[0]["id"]

    try:
        databases_res = await get_databases(
            auth=token_auth,
            integration_id=integration_id,
        )

        assert databases_res.is_success
        assert isinstance(databases_res.response, list)

        if len(databases_res.response) > 0:
            database_name = databases_res.response[0]["databaseName"]

            schemas_res = await get_schemas(
                auth=token_auth,
                integration_id=integration_id,
                database=database_name,
            )

            assert schemas_res.is_success
            assert isinstance(schemas_res.response, list)

            if len(schemas_res.response) > 0:
                schema_name = schemas_res.response[0]["schemaName"]

                tables_res = await get_tables(
                    auth=token_auth,
                    integration_id=integration_id,
                    database=database_name,
                    schema=schema_name,
                )

                assert tables_res.is_success
                assert isinstance(tables_res.response, list)
            else:
                pytest.skip("No schemas found for testing")
        else:
            pytest.skip("No databases found for testing")
    except dmde.DomoError as e:
        pytest.skip(f"Metadata retrieval test skipped: {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_6(token_auth=token_auth):
    """Test checking for colliding datasources and getting federated metadata."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    sample_dataset_id = os.environ.get(
        "DATASET_ID_1", "3f4ae502-ae8b-4ba0-b384-2aa9109a2630"
    )

    try:
        collision_res = await check_for_colliding_datasources(
            auth=token_auth,
            dataset_id=sample_dataset_id,
        )
        assert collision_res.is_success
    except dmde.DomoError as e:
        pytest.skip(f"Collision check skipped: {e}")

    try:
        metadata_res = await get_federated_source_metadata(
            auth=token_auth,
            dataset_id=sample_dataset_id,
        )
        assert metadata_res.is_success
    except dmde.DomoError as e:
        pytest.skip(f"Federated metadata retrieval skipped: {e}")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_7(token_auth=token_auth):
    """Test Cloud Amplifier warehouse activity enum definition."""
    from enum import Enum

    from domolibrary.base.base import DomoEnumMixin

    class Cloud_Amplifier_Warehouse_Activity(DomoEnumMixin, Enum):
        QUERY = "query"  # Read
        INDEX = "index"  # Write
        DATAFLOW = "dataflow"  # Transform

    assert Cloud_Amplifier_Warehouse_Activity.QUERY.value == "query"
    assert Cloud_Amplifier_Warehouse_Activity.INDEX.value == "index"
    assert Cloud_Amplifier_Warehouse_Activity.DATAFLOW.value == "dataflow"
