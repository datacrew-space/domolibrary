"""Unit tests for JupyterNotebook (from_content, update_from_string/file, dataflow)."""

from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

# Use a writable log path so cl does not try to create /logs (CI and local)
if "CL_DEFAULT_LOG_PATH" not in os.environ:
    _test_dir = Path(__file__).resolve().parent
    os.environ["CL_DEFAULT_LOG_PATH"] = str(_test_dir / "_logs" / "cl.log")

import pytest

# Avoid auth validation when building Content/JupyterNotebook in unit tests
pytestmark = [
    pytest.mark.usefixtures("_no_jupyter_auth_check"),
]


@pytest.fixture
def _no_jupyter_auth_check(monkeypatch):
    """Disable Jupyter auth check so we can use MagicMock auth in unit tests."""
    monkeypatch.setattr(
        "domolibrary.classes.DomoJupyter.Content.dmda.test_is_jupyter_auth",
        lambda *args, **kwargs: None,
    )


from domolibrary.classes.DomoJupyter.Content import (
    DomoJupyter_Content,
    JupyterNotebook,
    JupyterNotebook_DataflowError,
)


def _make_content(
    *,
    name: str = "test.ipynb",
    folder: str = "validate",
    file_type: str = "notebook",
    auth: MagicMock | None = None,
    dj_workspace: MagicMock | None = None,
) -> DomoJupyter_Content:
    auth = auth or MagicMock()
    return DomoJupyter_Content(
        name=name,
        folder=folder,
        last_modified=dt.datetime.now(dt.UTC),
        file_type=file_type,
        content={"cells": []},
        auth=auth,
        dj_workspace=dj_workspace,
    )


async def test_from_content_wraps_notebook_and_preserves_notebook_id():
    """from_content wraps a notebook Content and preserves optional notebook_id."""
    content = _make_content(name="foo.ipynb", folder="validate")
    nb = JupyterNotebook.from_content(content, notebook_id="uuid-123")
    assert isinstance(nb, JupyterNotebook)
    assert nb.name == "foo.ipynb"
    assert nb.folder == "validate"
    assert nb.notebook_id == "uuid-123"
    assert nb.content == content.content


async def test_from_content_accepts_notebook_by_file_type():
    """from_content accepts content with file_type=='notebook' even without .ipynb suffix."""
    content = _make_content(name="readme", file_type="notebook")
    nb = JupyterNotebook.from_content(content)
    assert nb.name == "readme"
    assert nb.file_type == "notebook"
    assert nb.notebook_id is None


async def test_from_content_raises_for_non_notebook():
    """from_content raises ValueError when content is not a notebook."""
    content = _make_content(name="script.py", file_type="file")
    with pytest.raises(ValueError, match="Content is not a notebook"):
        JupyterNotebook.from_content(content)


async def test_get_dataflow_raises_when_notebook_id_missing():
    """get_dataflow raises JupyterNotebook_DataflowError when notebook_id is None."""
    content = _make_content(dj_workspace=MagicMock())
    nb = JupyterNotebook.from_content(content, notebook_id=None)
    with pytest.raises(JupyterNotebook_DataflowError, match="notebook_id is required"):
        await nb.get_dataflow()


async def test_get_dataflow_raises_when_dj_workspace_missing():
    """get_dataflow raises JupyterNotebook_DataflowError when dj_workspace is None."""
    content = _make_content(dj_workspace=None)
    nb = JupyterNotebook.from_content(content, notebook_id="uuid-123")
    with pytest.raises(JupyterNotebook_DataflowError, match="dj_workspace is required"):
        await nb.get_dataflow()


async def test_get_dataflow_delegates_to_workspace():
    """get_dataflow delegates to workspace.get_notebook_dataflow when context is set."""
    mock_ws = MagicMock()
    mock_ws.get_notebook_dataflow = AsyncMock(return_value={"schedule": "daily"})
    content = _make_content(dj_workspace=mock_ws)
    nb = JupyterNotebook.from_content(content, notebook_id="uuid-456")
    result = await nb.get_dataflow()
    mock_ws.get_notebook_dataflow.assert_called_once_with(
        "uuid-456",
        return_raw=False,
        context=None,
    )
    assert result == {"schedule": "daily"}


async def test_update_dataflow_delegates_to_workspace():
    """update_dataflow delegates to workspace.update_notebook_dataflow when context is set."""
    mock_ws = MagicMock()
    mock_ws.update_notebook_dataflow = AsyncMock(return_value={"ok": True})
    content = _make_content(dj_workspace=mock_ws)
    nb = JupyterNotebook.from_content(content, notebook_id="uuid-789")
    body = {"schedule": {"cron": "0 0 * * *"}}
    result = await nb.update_dataflow(body)
    mock_ws.update_notebook_dataflow.assert_called_once_with(
        "uuid-789",
        body=body,
        return_raw=False,
        context=None,
    )
    assert result == {"ok": True}


async def test_schedule_dataflow_is_alias_for_update_dataflow():
    """schedule_dataflow delegates to update_dataflow (same as update_dataflow)."""
    mock_ws = MagicMock()
    mock_ws.update_notebook_dataflow = AsyncMock(return_value={"ok": True})
    content = _make_content(dj_workspace=mock_ws)
    nb = JupyterNotebook.from_content(content, notebook_id="uuid-sched")
    body = {"schedule": {}}
    await nb.schedule_dataflow(body)
    mock_ws.update_notebook_dataflow.assert_called_once_with(
        "uuid-sched",
        body=body,
        return_raw=False,
        context=None,
    )


async def test_update_from_string_sets_content_and_calls_update():
    """update_from_string parses JSON for .ipynb, sets content, and calls update."""
    content = _make_content()
    nb = JupyterNotebook.from_content(content)
    new_content = (
        '{"cells": [{"cell_type": "markdown", "source": ["hi"]}], "metadata": {}}'
    )
    with patch.object(nb, "update", new_callable=AsyncMock) as mock_update:
        await nb.update_from_string(new_content)
    assert nb.content == {
        "cells": [{"cell_type": "markdown", "source": ["hi"]}],
        "metadata": {},
    }
    mock_update.assert_called_once()


async def test_update_from_file_reads_and_updates():
    """update_from_file reads file (JSON for .ipynb), sets content, and calls update."""
    content = _make_content()
    nb = JupyterNotebook.from_content(content)
    ipynb_data = {"cells": [], "metadata": {"k": "v"}}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".ipynb", delete=False) as f:
        json.dump(ipynb_data, f)
        path = f.name
    try:
        with patch.object(nb, "update", new_callable=AsyncMock) as mock_update:
            await nb.update_from_file(path)
        assert nb.content == ipynb_data
        mock_update.assert_called_once()
    finally:
        Path(path).unlink(missing_ok=True)


async def test_export_inherited_returns_path():
    """JupyterNotebook uses inherited export(); returns path and writes content."""
    content = _make_content()
    nb = JupyterNotebook.from_content(content)
    with tempfile.TemporaryDirectory() as tmp:
        path = nb.export(target_parent=tmp, file_name="test.ipynb")
        assert path == str(Path(tmp) / "test.ipynb")
        assert Path(path).exists()
        written = Path(path).read_text()
        assert "cells" in written
