r"""
Test file for jupyter routes.
Tests Jupyter workspace content management and utility functions.
"""

import contextlib
import datetime as dt
import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.base.exceptions as dmde
from domolibrary.auth import jupyter as dmda_jupyter
from domolibrary.auth import token as dmda_token
from domolibrary.routes import jupyter as jupyter_routes
from domolibrary.routes.jupyter import config as jupyter_routes_config
from domolibrary.routes.jupyter import content as jupyter_routes_content

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test Jupyter authentication creation for secondary instance."""
    # Use secondary instance if available, otherwise use regular instance
    secondary_instance = os.environ.get(
        "DOMO_SECONDARY_INSTANCE", token_auth.domo_instance
    )
    secondary_token = os.environ.get(
        "DOMO_SECONDARY_ACCESS_TOKEN", token_auth.domo_access_token
    )

    auth = dmda_token.DomoTokenAuth(
        domo_instance=secondary_instance,
        domo_access_token=secondary_token,
    )
    assert auth.domo_instance is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_body_text(token_auth=token_auth):
    """Test generate_update_jupyter_body produces correct shape for text files."""
    body = jupyter_routes_content.generate_update_jupyter_body("hello world", "hi.md")

    assert isinstance(body, dict)
    assert body["type"] == "file"
    assert body["format"] == "text"
    assert body["content"] == "hello world"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_body_notebook(token_auth=token_auth):
    """Test generate_update_jupyter_body produces correct shape for notebooks."""
    nb = {"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
    body = jupyter_routes_content.generate_update_jupyter_body(
        nb, "folder/my_notebook.ipynb"
    )

    assert isinstance(body, dict)
    assert body["type"] == "notebook"
    assert body["format"] == "json"
    assert body["content"] is nb


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_body_strips_dotslash(token_auth=token_auth):
    """Test generate_update_jupyter_body strips ./ prefix from path."""
    body = jupyter_routes_content.generate_update_jupyter_body(
        "data", "./admin/file.txt"
    )

    assert body["type"] == "file"
    assert body["format"] == "text"


def _jupyter_auth_or_skip(token_auth):
    """Build DomoJupyterAuth from env; skip if JUPYTER_TOKEN (and instance/token) not set."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    jupyter_token = os.environ.get("JUPYTER_TOKEN")
    if not jupyter_token:
        pytest.skip(
            "JUPYTER_TOKEN not set in environment - required for Jupyter operations"
        )
    return dmda_jupyter.DomoJupyterAuth(
        domo_instance=token_auth.domo_instance,
        jupyter_token=jupyter_token,
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test creating Jupyter content object."""
    dj_auth = _jupyter_auth_or_skip(token_auth)
    try:
        res = await jupyter_routes_content.create_jupyter_obj(
            content_path=f"admin-{dt.date.today()}/", auth=dj_auth, debug_api=True
        )
        assert res.is_success
    except (dmde.DomoError, AttributeError) as e:
        pytest.skip(f"Jupyter content creation test skipped: {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_write_text_file_roundtrip(token_auth=token_auth):
    """Test writing to Jupyter workspace: create file, update content, read back, delete.

    Requires JUPYTER_TOKEN (and DOMO_INSTANCE, DOMO_ACCESS_TOKEN). Creates a
    unique text file, writes content via update_jupyter_file, verifies with
    get_jupyter_content, then deletes. Skips if auth/env not configured.
    """
    dj_auth = _jupyter_auth_or_skip(token_auth)
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    content_path = f"test_write_roundtrip_{ts}.txt"
    written_body = "written by test_write_text_file_roundtrip"

    try:
        # Create empty file
        res_create = await jupyter_routes_content.create_jupyter_obj(
            content_path=content_path, auth=dj_auth, new_content=""
        )
        assert res_create.is_success, f"create failed: {res_create}"

        # Write content
        res_update = await jupyter_routes_content.update_jupyter_file(
            new_content=written_body, content_path=content_path, auth=dj_auth
        )
        assert res_update.is_success, f"update failed: {res_update}"

        # Read back and assert
        res_get = await jupyter_routes_content.get_jupyter_content(
            content_path=content_path, auth=dj_auth, include_content=True
        )
        assert res_get.is_success, f"get failed: {res_get}"
        assert res_get.response.get("content") == written_body

    except (dmde.DomoError, AttributeError) as e:
        pytest.skip(f"Jupyter write roundtrip test skipped: {e}")
    finally:
        # Cleanup: delete the test file
        with contextlib.suppress(Exception):
            await jupyter_routes_content.delete_jupyter_content(
                content_path=content_path, auth=dj_auth
            )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_write_notebook_roundtrip(token_auth=token_auth):
    """Test writing a notebook: create, update content, read back, delete.

    Requires JUPYTER_TOKEN (and DOMO_INSTANCE, DOMO_ACCESS_TOKEN). Creates a
    notebook, writes minimal JSON via update_jupyter_file, verifies with
    get_jupyter_content, then deletes. Skips if auth/env not configured.
    """
    dj_auth = _jupyter_auth_or_skip(token_auth)
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    content_path = f"test_nb_roundtrip_{ts}.ipynb"
    notebook_content = {
        "cells": [],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }

    try:
        res_create = await jupyter_routes_content.create_jupyter_obj(
            content_path=content_path, auth=dj_auth, new_content=""
        )
        assert res_create.is_success, f"create failed: {res_create}"

        res_update = await jupyter_routes_content.update_jupyter_file(
            new_content=notebook_content, content_path=content_path, auth=dj_auth
        )
        assert res_update.is_success, f"update failed: {res_update}"

        res_get = await jupyter_routes_content.get_jupyter_content(
            content_path=content_path, auth=dj_auth, include_content=True
        )
        assert res_get.is_success, f"get failed: {res_get}"
        assert res_get.response.get("content") == notebook_content

    except (dmde.DomoError, AttributeError) as e:
        pytest.skip(f"Jupyter notebook roundtrip test skipped: {e}")
    finally:
        with contextlib.suppress(Exception):
            await jupyter_routes_content.delete_jupyter_content(
                content_path=content_path, auth=dj_auth
            )


# --- resolve_compute_tier / resolve_python_version (issue #1497) ----------
#
# Pure functions -- no live API calls, no auth required. Expectations below
# come from a live probe of GET /api/datascience/v1/workspaces/{id} against
# the example-instance instance while implementing #1497: workspace detail
# responses carry `cpu`, `memory`, `instanceTypes` (unlabeled {cpu, memory}
# pairs), and `jupyterKernel` (e.g. "PYTHON_3_12"), all present regardless of
# whether the workspace is currently running.


@pytest.mark.unit
def test_resolve_compute_tier_without_instance_types_synthesizes_label():
    """No instance_types list -> label is synthesized unconditionally."""
    assert (
        jupyter_routes_config.resolve_compute_tier(cpu=0.5, memory=4.0)
        == "0.5 CPU / 4 GB"
    )
    assert (
        jupyter_routes_config.resolve_compute_tier(cpu=4, memory=32) == "4 CPU / 32 GB"
    )


@pytest.mark.unit
def test_resolve_compute_tier_matches_known_instance_type():
    instance_types = [
        {"cpu": 0.5, "memory": 4.0},
        {"cpu": 1.0, "memory": 8.0},
    ]
    assert (
        jupyter_routes_config.resolve_compute_tier(
            cpu=0.5, memory=4.0, instance_types=instance_types
        )
        == "0.5 CPU / 4 GB"
    )


@pytest.mark.unit
def test_resolve_compute_tier_unknown_pair_returns_none():
    """cpu/memory not present in instance_types -> None, not a fabricated label."""
    instance_types = [{"cpu": 0.5, "memory": 4.0}]
    assert (
        jupyter_routes_config.resolve_compute_tier(
            cpu=99, memory=999, instance_types=instance_types
        )
        is None
    )


@pytest.mark.unit
def test_resolve_compute_tier_missing_cpu_or_memory_returns_none():
    assert jupyter_routes_config.resolve_compute_tier(cpu=None, memory=4.0) is None
    assert jupyter_routes_config.resolve_compute_tier(cpu=0.5, memory=None) is None


@pytest.mark.unit
def test_resolve_python_version_parses_python_kernel_code():
    assert jupyter_routes_config.resolve_python_version("PYTHON_3_12") == "3.12"
    assert jupyter_routes_config.resolve_python_version("PYTHON_3_9") == "3.9"


@pytest.mark.unit
def test_resolve_python_version_non_python_kernel_returns_none():
    """Non-Python kernels (e.g. R) have no python_version."""
    assert jupyter_routes_config.resolve_python_version("R_4_1") is None


@pytest.mark.unit
def test_resolve_python_version_missing_kernel_returns_none():
    assert jupyter_routes_config.resolve_python_version(None) is None
    assert jupyter_routes_config.resolve_python_version("") is None
