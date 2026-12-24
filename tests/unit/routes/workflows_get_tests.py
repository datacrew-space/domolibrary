"""Unit tests for the read-only workflow GET routes (mocked HTTP, no network)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import workflows as routes

BASE = "https://test-instance.domo.com/api/workflow"

CASES = [
    ("get_workflow_locks", ["m1"], "/v1/models/m1/locks"),
    ("get_workflow_permissions", ["m1"], "/v1/models/m1/permissions"),
    ("get_workflow_execution_metrics", ["m1"], "/v2/executions/metrics"),
    ("get_workflow_execution_outputs", ["e1"], "/v2/executions/e1/outputs"),
    ("get_workflow_models_usage", [], "/v2/models/usage"),
    ("get_workflow_trigger_form", ["m1", "1.0.0"], "/v2/models/m1/versions/1.0.0/form"),
    (
        "get_workflow_version_definition",
        ["w1", "1.0.0"],
        "/v2/models/w1/versions/1.0.0/definition",
    ),
    (
        "list_workflow_triggers_by_entity",
        ["CODEENGINE_FUNCTION", "ent1"],
        "/v2/triggers/entity/CODEENGINE_FUNCTION/ent1",
    ),
    ("list_workflow_triggers_by_model", ["w1"], "/v2/triggers/model/w1"),
    ("list_workflow_trigger_types", [], "/v2/triggers/types"),
]


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )


def _res(ok: bool):
    res = MagicMock(spec=ResponseGetData)
    res.is_success = ok
    res.response = {} if ok else {"message": "boom"}
    res.status = 200 if ok else 500
    return res


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), CASES)
async def test_route_gets_correct_url(mock_auth, fn, args, suffix):
    """Each route issues a GET to the expected /api/workflow path."""
    with patch("domolibrary.routes.workflows.gd.get_data", new_callable=AsyncMock) as m:
        m.return_value = _res(True)
        res = await getattr(routes, fn)(mock_auth, *args)
    assert res.is_success
    kw = m.call_args.kwargs
    assert kw["method"] == "GET"
    assert kw["url"] == f"{BASE}{suffix}"


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), CASES)
async def test_route_raises_on_failure(mock_auth, fn, args, suffix):
    """Each route raises Workflow_GET_Error on a non-2xx response."""
    with patch("domolibrary.routes.workflows.gd.get_data", new_callable=AsyncMock) as m:
        m.return_value = _res(False)
        with pytest.raises(routes.Workflow_GET_Error):
            await getattr(routes, fn)(mock_auth, *args)


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), CASES)
async def test_route_return_raw_skips_raise(mock_auth, fn, args, suffix):
    """return_raw=True hands back a failed response instead of raising."""
    failed = _res(False)
    with patch("domolibrary.routes.workflows.gd.get_data", new_callable=AsyncMock) as m:
        m.return_value = failed
        res = await getattr(routes, fn)(mock_auth, *args, return_raw=True)
    assert res is failed


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), CASES)
async def test_route_omits_params_when_none_given(mock_auth, fn, args, suffix):
    """Optional query params are not sent unless supplied."""
    with patch("domolibrary.routes.workflows.gd.get_data", new_callable=AsyncMock) as m:
        m.return_value = _res(True)
        await getattr(routes, fn)(mock_auth, *args)
    params = m.call_args.kwargs.get("params")
    if fn == "get_workflow_execution_metrics":
        assert params == {"modelId": "m1"}
    else:
        assert not params


QUERY_CASES = [
    (
        "get_workflow_execution_metrics",
        ["m1"],
        {
            "model_version": "1.0.0",
            "status": "FAILED",
            "trigger_types": "API,TIMER",
            "started_by": "42",
            "started_after": "2026-01-01T00:00:00Z",
            "finished_before": "2026-02-01T00:00:00Z",
        },
        {
            "modelId": "m1",
            "modelVersion": "1.0.0",
            "status": "FAILED",
            "triggerTypes": "API,TIMER",
            "startedBy": "42",
            "startedAfter": "2026-01-01T00:00:00Z",
            "finishedBefore": "2026-02-01T00:00:00Z",
        },
    ),
    (
        "get_workflow_models_usage",
        [],
        {"entity_type": "CODEENGINE_FUNCTION", "entity_id": "p1", "parts": "items"},
        {"entityType": "CODEENGINE_FUNCTION", "entityId": "p1", "parts": "items"},
    ),
    (
        "get_workflow_trigger_form",
        ["m1", "1.0.0"],
        {"trigger_id": "t1", "deployment_id": "d1"},
        {"triggerId": "t1", "deploymentId": "d1"},
    ),
    (
        "list_workflow_triggers_by_entity",
        ["CODEENGINE_FUNCTION", "e1"],
        {"entity_versions": "1.0.0"},
        {"entityVersions": "1.0.0"},
    ),
]


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "kwargs", "expected"), QUERY_CASES)
async def test_route_sends_query_params(mock_auth, fn, args, kwargs, expected):
    """Supplied optional args are sent as the documented query params."""
    with patch("domolibrary.routes.workflows.gd.get_data", new_callable=AsyncMock) as m:
        m.return_value = _res(True)
        await getattr(routes, fn)(mock_auth, *args, **kwargs)
    assert m.call_args.kwargs["params"] == expected
