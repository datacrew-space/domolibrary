r"""
Test file for DomoJupyterWorkspace class and DomoJupyterWorkspaces manager.
Tests Jupyter workspace retrieval and manager operations.
"""

import datetime as dt
import os
from pathlib import Path
from unittest.mock import ANY, AsyncMock, MagicMock, patch

# Writable log path so crew_logger does not try to create /logs
if "CREW_LOGGER_DEFAULT_LOG_PATH" not in os.environ:
    os.environ["CREW_LOGGER_DEFAULT_LOG_PATH"] = str(
        Path(__file__).resolve().parent / "_logs" / "crew_logger.log"
    )

from types import SimpleNamespace

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoJupyter.Jupyter import (
    DomoJupyterWorkspace,
    DomoJupyterWorkspaces,
    _disk_relative_under_remote,
    _join_remote_path,
    _jupyter_item_remote_path,
    _normalize_remote_folder,
)
from domolibrary.client import response as rgd
from domolibrary.client.context import RouteContext
from domolibrary.routes.jupyter.exceptions import Jupyter_GET_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_JUPYTER_WORKSPACE_ID = os.environ.get("JUPYTER_WORKSPACE_ID_1")


@pytest.mark.asyncio
async def test_jupyter_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of Jupyter workspace by ID."""
    if not TEST_JUPYTER_WORKSPACE_ID:
        pytest.skip("JUPYTER_WORKSPACE_ID_1 not set in environment")

    workspace = await DomoJupyterWorkspace.get_by_id(
        auth=token_auth,
        workspace_id=TEST_JUPYTER_WORKSPACE_ID,
    )

    assert workspace is not None
    assert isinstance(workspace, DomoJupyterWorkspace)
    assert workspace.id == TEST_JUPYTER_WORKSPACE_ID


@pytest.mark.asyncio
async def test_jupyter_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_JUPYTER_WORKSPACE_ID:
        pytest.skip("JUPYTER_WORKSPACE_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    workspace = await DomoJupyterWorkspace.get_by_id(
        auth=token_auth,
        workspace_id=TEST_JUPYTER_WORKSPACE_ID,
        context=context,
    )

    assert workspace is not None


@pytest.mark.asyncio
async def test_jupyter_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_JUPYTER_WORKSPACE_ID:
        pytest.skip("JUPYTER_WORKSPACE_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    workspace1 = await DomoJupyterWorkspace.get_by_id(
        auth=token_auth,
        workspace_id=TEST_JUPYTER_WORKSPACE_ID,
        context=context1,
    )

    workspace2 = await DomoJupyterWorkspace.get_by_id(
        auth=token_auth,
        workspace_id=TEST_JUPYTER_WORKSPACE_ID,
        context=context1,
    )

    assert workspace1.id == workspace2.id


@pytest.mark.asyncio
async def test_jupyter_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(Jupyter_GET_Error):
        await DomoJupyterWorkspace.get_by_id(
            auth=token_auth,
            workspace_id="invalid-workspace-id-12345",
        )


@pytest.mark.asyncio
async def test_jupyter_workspaces_manager_get(token_auth=token_auth):
    """Test DomoJupyterWorkspaces.get() retrieves list of workspaces."""
    workspaces_manager = DomoJupyterWorkspaces(auth=token_auth)
    workspaces = await workspaces_manager.get(maximum=5)

    assert workspaces is not None
    assert isinstance(workspaces, list)
    assert len(workspaces) <= 5

    if len(workspaces) > 0:
        assert isinstance(workspaces[0], DomoJupyterWorkspace)


def _make_workspace_for_dataflow_tests():
    """Minimal DomoJupyterWorkspace for unit-testing dataflow delegation (no live API)."""
    auth = MagicMock()
    now = dt.datetime.now(dt.UTC)
    return DomoJupyterWorkspace(
        auth=auth,
        id="workspace-uuid-dataflow-test",
        name="Test",
        description="",
        created_dt=now,
        updated_dt=now,
        owner={},
        cpu="1",
        memory=1024,
        raw={},
        instances=[],
    )


@pytest.mark.asyncio
async def test_workspace_get_notebook_dataflow_delegates_to_route():
    """get_notebook_dataflow delegates to jupyter_routes with workspace_id and auth."""
    workspace = _make_workspace_for_dataflow_tests()
    mock_response = rgd.ResponseGetData(
        status=200,
        response={"schedule": {"cron": "0 0 * * *"}},
        is_success=True,
    )
    with patch(
        "domolibrary.routes.jupyter.content.get_notebook_dataflow",
        new_callable=AsyncMock,
        return_value=mock_response,
    ) as mock_get:
        result = await workspace.get_notebook_dataflow(
            notebook_id="notebook-uuid-123",
            return_raw=False,
        )
        mock_get.assert_called_once_with(
            auth=workspace.auth,
            workspace_id=workspace.id,
            notebook_id="notebook-uuid-123",
            return_raw=False,
            context=ANY,
        )
        assert result is mock_response
        assert result.response == {"schedule": {"cron": "0 0 * * *"}}


@pytest.mark.asyncio
async def test_workspace_update_notebook_dataflow_delegates_to_route():
    """update_notebook_dataflow delegates to jupyter_routes with workspace_id, notebook_id, body."""
    workspace = _make_workspace_for_dataflow_tests()
    body = {"schedule": {"cron": "0 12 * * *"}}
    mock_response = rgd.ResponseGetData(
        status=200,
        response={"ok": True},
        is_success=True,
    )
    with patch(
        "domolibrary.routes.jupyter.content.update_notebook_dataflow",
        new_callable=AsyncMock,
        return_value=mock_response,
    ) as mock_update:
        result = await workspace.update_notebook_dataflow(
            notebook_id="notebook-uuid-456",
            body=body,
            return_raw=False,
        )
        mock_update.assert_called_once_with(
            auth=workspace.auth,
            workspace_id=workspace.id,
            notebook_id="notebook-uuid-456",
            body=body,
            return_raw=False,
            context=ANY,
        )
        assert result is mock_response


def test_normalize_remote_folder_strips_slashes():
    assert _normalize_remote_folder("  validate/ ") == "validate"
    assert _normalize_remote_folder("") == ""


def test_jupyter_item_remote_path_joins_folder_and_name():
    item = SimpleNamespace(folder="validate", name="a.ipynb")
    assert _jupyter_item_remote_path(item) == "validate/a.ipynb"


def test_disk_relative_under_remote_strips_prefix():
    assert _disk_relative_under_remote("validate/a.ipynb", "validate") == "a.ipynb"
    assert _disk_relative_under_remote("a/b.py", "") == "a/b.py"


def test_join_remote_path_prefix():
    assert _join_remote_path("imports", "lib/x.py") == "imports/lib/x.py"
    assert _join_remote_path("", "x.py") == "x.py"
    assert _join_remote_path("staging", "") == "staging"
