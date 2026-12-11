"""Mocked unit tests for the read-only workflow GET class methods (no network).

Each class method must delegate to its ``routes.workflows`` function with the
right arguments and hand back the route's ``ResponseGetData`` untouched.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoWorkflow.core import DomoWorkflow, DomoWorkflows
from domolibrary.classes.DomoWorkflow.trigger import DomoWorkflow_Trigger_Timer
from domolibrary.classes.DomoWorkflow.version import DomoWorkflow_Version
from domolibrary.client.context import RouteContext
from domolibrary.client.response import ResponseGetData

ROUTES = "domolibrary.routes.workflows"


@pytest.fixture
def auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="tok"
    )


@pytest.fixture
def res():
    return MagicMock(spec=ResponseGetData)


def _patched(name: str, res):
    return patch(f"{ROUTES}.{name}", new=AsyncMock(return_value=res))


async def test_workflow_get_locks(auth, res):
    wf = DomoWorkflow(id="m1", auth=auth)
    with _patched("get_workflow_locks", res) as route:
        out = await wf.get_locks(return_raw=True)
    assert out is res
    kw = route.await_args.kwargs
    assert kw["auth"] is auth
    assert kw["model_id"] == "m1"
    assert kw["return_raw"] is True
    assert isinstance(kw["context"], RouteContext)


async def test_workflow_get_permissions(auth, res):
    wf = DomoWorkflow(id="m1", auth=auth)
    with _patched("get_workflow_permissions", res) as route:
        out = await wf.get_permissions()
    assert out is res
    assert route.await_args.kwargs["model_id"] == "m1"
    assert route.await_args.kwargs["return_raw"] is False


async def test_workflow_get_execution_metrics(auth, res):
    wf = DomoWorkflow(id="m1", auth=auth)
    with _patched("get_workflow_execution_metrics", res) as route:
        out = await wf.get_execution_metrics(
            model_version="1.0.0",
            status="COMPLETED",
            trigger_types="TIMER",
            started_by="u1",
            started_after="a",
            finished_before="b",
        )
    assert out is res
    kw = route.await_args.kwargs
    assert kw["model_id"] == "m1"
    assert kw["model_version"] == "1.0.0"
    assert kw["status"] == "COMPLETED"
    assert kw["trigger_types"] == "TIMER"
    assert kw["started_by"] == "u1"
    assert kw["started_after"] == "a"
    assert kw["finished_before"] == "b"


async def test_workflows_get_models_usage(auth, res):
    with _patched("get_workflow_models_usage", res) as route:
        out = await DomoWorkflows(auth=auth).get_models_usage(
            entity_type="CODEENGINE_PACKAGE", entity_id="p1", parts="x"
        )
    assert out is res
    kw = route.await_args.kwargs
    assert kw["auth"] is auth
    assert (kw["entity_type"], kw["entity_id"], kw["parts"]) == (
        "CODEENGINE_PACKAGE",
        "p1",
        "x",
    )


async def test_version_get_trigger_form(auth, res):
    ver = DomoWorkflow_Version(model_id="m1", version="1.0.0")
    with _patched("get_workflow_trigger_form", res) as route:
        out = await ver.get_trigger_form(auth=auth, trigger_id="t1", deployment_id="d1")
    assert out is res
    kw = route.await_args.kwargs
    assert (kw["model_id"], kw["version"]) == ("m1", "1.0.0")
    assert (kw["trigger_id"], kw["deployment_id"]) == ("t1", "d1")


async def test_version_get_definition(auth, res):
    ver = DomoWorkflow_Version(model_id="m1", version="2.0.0")
    with _patched("get_workflow_version_definition", res) as route:
        out = await ver.get_definition(auth=auth)
    assert out is res
    kw = route.await_args.kwargs
    assert (kw["workflow_id"], kw["version_number"]) == ("m1", "2.0.0")


async def test_version_methods_need_auth():
    ver = DomoWorkflow_Version(model_id="m1", version="1.0.0")
    with pytest.raises(ValueError, match="auth is required"):
        await ver.get_definition()
    with pytest.raises(ValueError, match="auth is required"):
        await ver.get_trigger_form()


async def test_version_uses_parent_auth(auth, res):
    wf = DomoWorkflow(id="m1", auth=auth)
    ver = DomoWorkflow_Version(model_id="m1", version="1.0.0", parent=wf)
    with _patched("get_workflow_version_definition", res) as route:
        await ver.get_definition()
    assert route.await_args.kwargs["auth"] is auth


async def test_trigger_list_by_entity(auth, res):
    with _patched("list_workflow_triggers_by_entity", res) as route:
        out = await DomoWorkflow_Trigger_Timer.list_by_entity(
            auth=auth, entity_type="USER", entity_id="e1", entity_versions="1"
        )
    assert out is res
    kw = route.await_args.kwargs
    assert (kw["entity_type"], kw["entity_id"], kw["entity_versions"]) == (
        "USER",
        "e1",
        "1",
    )


async def test_trigger_list_by_model(auth, res):
    with _patched("list_workflow_triggers_by_model", res) as route:
        out = await DomoWorkflow_Trigger_Timer.list_by_model(
            auth=auth, workflow_id="w1"
        )
    assert out is res
    assert route.await_args.kwargs["workflow_id"] == "w1"


async def test_trigger_list_types(auth, res):
    with _patched("list_workflow_trigger_types", res) as route:
        out = await DomoWorkflow_Trigger_Timer.list_trigger_types(auth=auth)
    assert out is res
    assert route.await_args.kwargs["auth"] is auth


async def test_workflow_list_triggers(auth, res):
    wf = DomoWorkflow(id="m1", auth=auth)
    with _patched("list_workflow_triggers_by_model", res) as route:
        out = await wf.list_triggers()
    assert out is res
    assert route.await_args.kwargs["workflow_id"] == "m1"
