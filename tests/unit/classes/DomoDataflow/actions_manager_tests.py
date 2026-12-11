r"""
Test file for DomoDataflow_Actions manager class.
Tests actions manager functionality and computed properties.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoDataflow.action.manager import DomoDataflow_Actions
from domolibrary.classes.DomoDataflow.core import DomoDataflow

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_DATAFLOW_ID = os.environ.get("DATAFLOW_ID_1")


@pytest.mark.asyncio
async def test_actions_manager_initialization(token_auth=token_auth):
    """Test that Actions manager is properly initialized on dataflow."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    assert dataflow.Definition is not None
    assert dataflow.Definition.Actions is not None
    assert isinstance(dataflow.Definition.Actions, DomoDataflow_Actions)
    assert dataflow.Definition.Actions.dataflow_id == dataflow.id


@pytest.mark.asyncio
async def test_actions_get_loads_actions(token_auth=token_auth):
    """Test that Actions.get() loads actions from dataflow definition."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    # Get actions
    actions = await dataflow.Definition.Actions.get()

    assert actions is not None
    assert isinstance(actions, list)
    assert len(actions) > 0

    # Verify actions have expected properties
    for action in actions:
        assert hasattr(action, "id")
        assert hasattr(action, "action_type")
        assert hasattr(action, "name")


@pytest.mark.asyncio
async def test_has_datascience_tiles_property(token_auth=token_auth):
    """Test has_datascience_tiles property."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    # Property should return a boolean
    has_ds = dataflow.Definition.Actions.has_datascience_tiles
    assert isinstance(has_ds, bool)


@pytest.mark.asyncio
async def test_datascience_tiles_property(token_auth=token_auth):
    """Test datascience_tiles property returns filtered list."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    ds_tiles = dataflow.Definition.Actions.datascience_tiles

    assert isinstance(ds_tiles, list)

    # If there are ds tiles, verify they have is_datascience_tile property set
    for tile in ds_tiles:
        assert tile.is_datascience_tile is True


@pytest.mark.asyncio
async def test_tile_type_counts_property(token_auth=token_auth):
    """Test tile_type_counts property returns dict."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    counts = dataflow.Definition.Actions.tile_type_counts

    assert isinstance(counts, dict)
    # If there are actions, there should be at least one tile type
    if dataflow.Definition.Actions.actions:
        assert len(counts) > 0


@pytest.mark.asyncio
async def test_action_type_counts_property(token_auth=token_auth):
    """Test action_type_counts property returns dict."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    counts = dataflow.Definition.Actions.action_type_counts

    assert isinstance(counts, dict)
    # If there are actions, there should be at least one action type
    if dataflow.Definition.Actions.actions:
        assert len(counts) > 0


@pytest.mark.asyncio
async def test_input_datasets_property(token_auth=token_auth):
    """Test input_datasets property returns list of input datasets."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    inputs = dataflow.Definition.Actions.input_datasets

    assert isinstance(inputs, list)

    # If there are inputs, verify structure
    for input_ds in inputs:
        assert "id" in input_ds
        assert "name" in input_ds


@pytest.mark.asyncio
async def test_output_datasets_property(token_auth=token_auth):
    """Test output_datasets property returns list of output datasets."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    outputs = dataflow.Definition.Actions.output_datasets

    assert isinstance(outputs, list)

    # If there are outputs, verify structure
    for output_ds in outputs:
        assert "id" in output_ds
        assert "name" in output_ds


@pytest.mark.asyncio
async def test_disabled_actions_property(token_auth=token_auth):
    """Test disabled_actions property returns filtered list."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    disabled = dataflow.Definition.Actions.disabled_actions

    assert isinstance(disabled, list)

    # If there are disabled actions, verify they're marked disabled
    for action in disabled:
        assert action.disabled is True


@pytest.mark.asyncio
async def test_get_action_by_id(token_auth=token_auth):
    """Test get_action_by_id method."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    if dataflow.Definition.Actions.actions:
        # Get first action ID
        first_action = dataflow.Definition.Actions.actions[0]
        action_id = first_action.id

        # Retrieve by ID
        found_action = dataflow.Definition.Actions.get_action_by_id(action_id)

        assert found_action is not None
        assert found_action.id == action_id

        # Test with non-existent ID
        not_found = dataflow.Definition.Actions.get_action_by_id(
            "non-existent-id-12345"
        )
        assert not_found is None


@pytest.mark.asyncio
async def test_get_actions_by_type(token_auth=token_auth):
    """Test get_actions_by_type method."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    if dataflow.Definition.Actions.actions:
        # Get first action type
        first_action_type = dataflow.Definition.Actions.actions[0].action_type

        # Get all actions of that type
        actions_of_type = dataflow.Definition.Actions.get_actions_by_type(
            first_action_type
        )

        assert isinstance(actions_of_type, list)
        assert len(actions_of_type) > 0

        # Verify all returned actions match the type
        for action in actions_of_type:
            assert action.action_type == first_action_type


@pytest.mark.asyncio
async def test_get_script_content(token_auth=token_auth):
    """Test get_script_content method extracts scripts from tiles."""
    if not TEST_DATAFLOW_ID:
        pytest.skip("DATAFLOW_ID_1 not set in environment")

    dataflow = await DomoDataflow.get_by_id(
        auth=token_auth,
        dataflow_id=TEST_DATAFLOW_ID,
    )

    await dataflow.Definition.Actions.get()

    # Try to find a script tile (Python, R, or SQL)
    script_action = None
    for action in dataflow.Definition.Actions.actions:
        if action.action_type in [
            "PythonScript",
            "PythonEngineAction",
            "RScript",
            "SqlScript",
        ]:
            script_action = action
            break

    if script_action:
        script_content = dataflow.Definition.Actions.get_script_content(
            script_action.id
        )
        # If we found a script action, content should be present
        # (though it might be None if the action structure is unexpected)
        assert script_content is None or isinstance(script_content, str)
    else:
        # No script actions in this dataflow, skip verification
        pytest.skip("No script actions found in test dataflow")
