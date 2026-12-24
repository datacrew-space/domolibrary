r"""
Unit tests for issue #1497: DomoJupyterWorkspace.compute_tier /
python_version fields and their population in from_dict().

All API calls are mocked -- no live network access, no env vars required.
"""

import os
from pathlib import Path
from unittest.mock import MagicMock

# Writable log path so crew_logger does not try to create /logs
if "CREW_LOGGER_DEFAULT_LOG_PATH" not in os.environ:
    os.environ["CREW_LOGGER_DEFAULT_LOG_PATH"] = str(
        Path(__file__).resolve().parent / "_logs" / "crew_logger.log"
    )

import datetime as dt

from domolibrary.classes.DomoJupyter.Jupyter import DomoJupyterWorkspace


def _make_raw_workspace(**overrides) -> dict:
    raw = {
        "id": "workspace-uuid-1",
        "name": "AdventureWorksETL",
        "description": "",
        "created": "2026-07-15T17:20:55.279+00:00",
        "updated": "2026-07-15T17:25:34.373+00:00",
        "lastRun": "2026-07-15T17:20:56.047+00:00",
        "instances": [],
        "owner": 6221504420,
        "cpu": 0.5,
        "memory": 4.0,
        "jupyterKernel": "PYTHON_3_12",
        "instanceTypes": [
            {"cpu": 0.5, "memory": 4.0},
            {"cpu": 1.0, "memory": 8.0},
        ],
        "collectionConfiguration": [],
    }
    raw.update(overrides)
    return raw


def _make_workspace(**overrides) -> DomoJupyterWorkspace:
    """Minimal DomoJupyterWorkspace for unit testing (no live API)."""
    auth = MagicMock()
    now = dt.datetime.now(dt.UTC)
    defaults = {
        "auth": auth,
        "id": "workspace-uuid-1",
        "name": "Test",
        "description": "",
        "created_dt": now,
        "updated_dt": now,
        "owner": 12345,
        "cpu": 0.5,
        "memory": 4.0,
        "raw": {},
        "instances": [],
    }
    defaults.update(overrides)
    return DomoJupyterWorkspace(**defaults)


def test_from_dict_populates_compute_tier_and_python_version():
    obj = _make_raw_workspace()
    auth = MagicMock()

    workspace = DomoJupyterWorkspace.from_dict(obj=obj, auth=auth)

    assert workspace.compute_tier == "0.5 CPU / 4 GB"
    assert workspace.python_version == "3.12"


def test_from_dict_r_kernel_has_no_python_version():
    obj = _make_raw_workspace(jupyterKernel="R_4_1")
    auth = MagicMock()

    workspace = DomoJupyterWorkspace.from_dict(obj=obj, auth=auth)

    assert workspace.python_version is None


def test_from_dict_unknown_cpu_memory_pair_has_no_compute_tier():
    obj = _make_raw_workspace(
        cpu=99,
        memory=999,
        instanceTypes=[{"cpu": 0.5, "memory": 4.0}],
    )
    auth = MagicMock()

    workspace = DomoJupyterWorkspace.from_dict(obj=obj, auth=auth)

    assert workspace.compute_tier is None


def test_workspace_backward_compatible_without_new_fields():
    """Existing callers that don't pass compute_tier/python_version still work."""
    workspace = _make_workspace()

    assert workspace.compute_tier is None
    assert workspace.python_version is None
