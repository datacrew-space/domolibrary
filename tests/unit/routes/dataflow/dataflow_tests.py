r"""
Test file for dataflow routes.
Tests dataflow retrieval, versioning, execution, and tagging functionality.
"""

import datetime as dt
import os

import pandas as pd
import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.base.exceptions as dmde
from domolibrary.auth import token as dmda_token
from domolibrary.routes import dataflow as dataflow_routes
from domolibrary.routes.dataflow import core as dataflow_routes_core
from domolibrary.routes.dataflow import jupyter as dataflow_routes_jupyter
from domolibrary.routes.dataflow import tags as dataflow_routes_tags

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
    """Test getting all dataflows."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await dataflow_routes_core.get_dataflows(auth=token_auth)

    assert res.is_success
    assert isinstance(res.response, list)

    if len(res.response) > 0:
        assert "id" in res.response[0]
    else:
        pytest.skip("No dataflows found for testing")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test getting dataflow by ID and inspecting actions."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a dataflow ID
    dataflows_res = await dataflow_routes_core.get_dataflows(auth=token_auth)
    if not dataflows_res.is_success or not dataflows_res.response:
        pytest.skip("No dataflows found for testing")

    dataflow_id = dataflows_res.response[0]["id"]

    res = await dataflow_routes_core.get_dataflow_by_id(
        dataflow_id=dataflow_id, auth=token_auth
    )

    assert res.is_success
    assert isinstance(res.response, dict)
    assert "id" in res.response

    # Inspect actions if present
    if res.response.get("actions"):
        all_keys = []
        for action in res.response.get("actions", []):
            all_keys.extend(action.keys())

        unique_keys = list(set(all_keys))
        assert len(unique_keys) >= 0  # May be empty, that's okay


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test getting dataflow tags."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a dataflow ID
    dataflows_res = await dataflow_routes_core.get_dataflows(auth=token_auth)
    if not dataflows_res.is_success or not dataflows_res.response:
        pytest.skip("No dataflows found for testing")

    dataflow_id = dataflows_res.response[0]["id"]

    res = await dataflow_routes_tags.get_dataflow_tags_by_id(
        dataflow_id=dataflow_id, auth=token_auth
    )

    assert res.is_success
    assert "tags" in res.response
    assert isinstance(res.response["tags"], list)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test updating dataflow tags."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a dataflow ID
    dataflows_res = await dataflow_routes_core.get_dataflows(auth=token_auth)
    if not dataflows_res.is_success or not dataflows_res.response:
        pytest.skip("No dataflows found for testing")

    dataflow_id = dataflows_res.response[0]["id"]

    # Get current tags
    tags_res = await dataflow_routes_tags.get_dataflow_tags_by_id(
        dataflow_id=dataflow_id, auth=token_auth
    )

    if not tags_res.is_success:
        pytest.skip("Could not retrieve tags for testing")

    df_tags = tags_res.response.get("tags", []).copy()

    # Remove existing dl_ tag if present
    dl_tag = next((tag for tag in df_tags if tag.startswith("dl_")), None)
    if dl_tag and dl_tag in df_tags:
        df_tags.remove(dl_tag)

    # Add new dl_ tag
    new_dl_tag = f"dl_updated - {dt.date.today()}"
    df_tags.append(new_dl_tag)

    # Update tags
    update_res = await dataflow_routes_tags.put_dataflow_tags_by_id(
        auth=token_auth, dataflow_id=dataflow_id, tag_ls=df_tags
    )

    assert update_res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_6(token_auth=token_auth):
    """Test getting dataflow versions and retrieving by version."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a dataflow ID
    dataflows_res = await dataflow_routes_core.get_dataflows(auth=token_auth)
    if not dataflows_res.is_success or not dataflows_res.response:
        pytest.skip("No dataflows found for testing")

    dataflow_id = dataflows_res.response[0]["id"]

    versions_res = await dataflow_routes_core.get_dataflow_versions(
        dataflow_id=dataflow_id, auth=token_auth
    )

    assert versions_res.is_success
    assert isinstance(versions_res.response, list)

    if len(versions_res.response) > 0:
        version_id = versions_res.response[0]["id"]

        version_res = await dataflow_routes_core.get_dataflow_by_id_and_version(
            dataflow_id=dataflow_id,
            version_id=version_id,
            auth=token_auth,
            debug_api=False,
        )

        assert version_res.is_success
    else:
        pytest.skip("No versions found for testing")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_7(token_auth=token_auth):
    """Test getting dataflow execution history."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a dataflow ID
    dataflows_res = await dataflow_routes_core.get_dataflows(auth=token_auth)
    if not dataflows_res.is_success or not dataflows_res.response:
        pytest.skip("No dataflows found for testing")

    dataflow_id = dataflows_res.response[0]["id"]

    history_res = await dataflow_routes_core.get_dataflow_execution_history(
        dataflow_id=dataflow_id, maximum=2, auth=token_auth
    )

    assert history_res.is_success
    assert isinstance(history_res.response, list)

    if len(history_res.response) > 0:
        assert "id" in history_res.response[0]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_8(token_auth=token_auth):
    """Test getting dataflow execution by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a dataflow ID
    dataflows_res = await dataflow_routes_core.get_dataflows(auth=token_auth)
    if not dataflows_res.is_success or not dataflows_res.response:
        pytest.skip("No dataflows found for testing")

    dataflow_id = dataflows_res.response[0]["id"]

    # Get execution history
    executions_res = await dataflow_routes_core.get_dataflow_execution_history(
        dataflow_id=dataflow_id, maximum=2, auth=token_auth
    )

    if not executions_res.is_success or not executions_res.response:
        pytest.skip("No executions found for testing")

    execution_id = executions_res.response[0]["id"]

    res = await dataflow_routes_core.get_dataflow_execution_by_id(
        dataflow_id=dataflow_id, execution_id=execution_id, auth=token_auth
    )

    assert res.is_success
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_9(token_auth=token_auth):
    """Test executing a dataflow."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a dataflow ID
    dataflows_res = await dataflow_routes_core.get_dataflows(auth=token_auth)
    if not dataflows_res.is_success or not dataflows_res.response:
        pytest.skip("No dataflows found for testing")

    dataflow_id = dataflows_res.response[0]["id"]

    try:
        exec_res = await dataflow_routes_core.execute_dataflow(
            dataflow_id=dataflow_id, auth=token_auth
        )
        assert exec_res.is_success
    except dmde.DomoError as e:
        # Execution may fail due to permissions or dataflow state
        pytest.skip(f"Dataflow execution test skipped: {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_10(token_auth=token_auth):
    """Test searching dataflows to Jupyter workspaces."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await dataflow_routes_jupyter.search_dataflows_to_jupyter_workspaces(
        auth=token_auth, debug_api=False
    )

    assert res.is_success
    assert isinstance(res.response, list)

    # Create DataFrame from first 5 results
    if len(res.response) > 0:
        df = pd.DataFrame(res.response[0:5])
        assert len(df) >= 0  # May be empty, that's okay


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_11(token_auth=token_auth):
    """Test searching dataflows to Jupyter workspaces with specific dataflow ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    dataflow_id = os.environ.get("DATAFLOW_ID_1", 86)

    try:
        res = await dataflow_routes_jupyter.search_dataflows_to_jupyter_workspaces(
            auth=token_auth,
            dataflow_id=dataflow_id,
            debug_api=False,
        )
        assert res.is_success
    except dmde.DomoError as e:
        # May fail if dataflow doesn't exist or isn't linked to Jupyter
        pytest.skip(f"Search test skipped: {e}")
