"""Test ignore_folders parameter in Jupyter content routes."""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import jupyter as dmda_jupyter
from domolibrary.routes.jupyter.content import _jupyter_item_name_is_hidden

load_dotenv()


@pytest.mark.unit
def test_jupyter_item_name_is_hidden():
    assert _jupyter_item_name_is_hidden(".git") is True
    assert _jupyter_item_name_is_hidden(".env") is True
    assert _jupyter_item_name_is_hidden("README.md") is False
    assert _jupyter_item_name_is_hidden("") is False


@pytest.mark.unit
def test_path_filtering_logic():
    """Test that path filtering correctly matches segments."""
    # Test data
    test_paths = [
        {"name": "stdout", "path": "recent_executions/file.ipynb/2025-07-17/stdout"},
        {"name": "test.py", "path": "domolibrary/test.py"},
        {"name": "main.ipynb", "path": "notebooks/main.ipynb"},
        {"name": "config.py", "path": "domolibrary/config/config.py"},
        {"name": "temp.txt", "path": "temp/temp.txt"},
    ]

    ignore_folders = ["domolibrary", "temp"]

    # Filter paths
    filtered = [
        f
        for f in test_paths
        if not any(ign in f["path"].split("/") for ign in ignore_folders)
    ]

    # Verify results
    assert len(filtered) == 2, f"Expected 2 paths, got {len(filtered)}"
    assert filtered[0]["name"] == "stdout"
    assert filtered[1]["name"] == "main.ipynb"

    print("✓ Path filtering logic works correctly")
    print(f"  Original: {len(test_paths)} paths")
    print(f"  Filtered: {len(filtered)} paths")
    print(f"  Removed: {[p['name'] for p in test_paths if p not in filtered]}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_content_with_ignore_folders():
    """Test get_content with ignore_folders parameter."""
    # Note: This requires actual Jupyter auth - for integration testing
    jupyter_token = os.environ.get("JUPYTER_TOKEN")
    if not jupyter_token:
        pytest.skip("JUPYTER_TOKEN not set in environment")

    if not os.environ.get("DOMO_INSTANCE"):
        pytest.skip("DOMO_INSTANCE not set in environment")

    auth = dmda_jupyter.DomoJupyterAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        jupyter_token=jupyter_token,
    )

    from domolibrary.routes.jupyter import content as jupyter_routes

    # Test with ignore_folders
    res = await jupyter_routes.get_content(
        auth=auth,
        ignore_folders=["domolibrary", ".ipynb_checkpoints"],
        return_raw=True,
    )

    assert res.is_success
    assert isinstance(res.response, list)

    # Verify no ignored folders in results
    for item in res.response:
        path_segments = item.get("path", "").split("/")
        assert "domolibrary" not in path_segments
        assert ".ipynb_checkpoints" not in path_segments


if __name__ == "__main__":
    import asyncio

    # Run unit test
    test_path_filtering_logic()

    # Run integration test if credentials available
    asyncio.run(test_get_content_with_ignore_folders())
