"""DomoDataflows: the one collection class for an instance's dataflows.

Routes are mocked at the route boundary; no Domo instance is contacted.
"""

import importlib
import inspect
import pkgutil

import pytest

import domolibrary.classes as classes_pkg
import domolibrary.classes.DomoDataflow as dataflow_pkg
from domolibrary.base.entities import DomoManager
from domolibrary.classes.DomoDataflow.core import DomoDataflow
from domolibrary.classes.DomoDataflow.manager import DomoDataflows
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import dataflow as dataflow_routes
from domolibrary.routes.dataflow import core as dataflow_routes_core


class _StubAuth:
    domo_instance = "stub-instance"


def _response(body) -> ResponseGetData:
    return ResponseGetData(status=200, response=body, is_success=True)


def _classes_named(name: str) -> list[type]:
    found = []
    for module_info in pkgutil.walk_packages(
        classes_pkg.__path__, "domolibrary.classes."
    ):
        module = importlib.import_module(module_info.name)
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__name__ == name and cls.__module__ == module.__name__:
                found.append(cls)
    return found


def test_package_defines_exactly_one_domodataflows_class():
    assert len(_classes_named("DomoDataflows")) == 1


def test_domodataflows_is_a_manager():
    assert issubclass(DomoDataflows, DomoManager)
    assert DomoDataflows is _classes_named("DomoDataflows")[0]
    assert not hasattr(dataflow_pkg, "DomoDataflows")


async def test_get_returns_the_instances_dataflows(monkeypatch):
    async def fake_get_dataflows(auth, *, context=None, **kwargs):
        return _response([{"id": "1"}, {"id": "2"}])

    async def fake_get_dataflow_by_id(auth, dataflow_id, *, context=None, **kwargs):
        return _response({"id": dataflow_id, "name": f"flow {dataflow_id}"})

    monkeypatch.setattr(dataflow_routes_core, "get_dataflows", fake_get_dataflows)
    monkeypatch.setattr(
        dataflow_routes_core, "get_dataflow_by_id", fake_get_dataflow_by_id
    )

    dataflows = await DomoDataflows(auth=_StubAuth()).get()

    assert all(isinstance(df, DomoDataflow) for df in dataflows)
    assert [(df.id, df.name) for df in dataflows] == [
        ("1", "flow 1"),
        ("2", "flow 2"),
    ]


async def test_get_return_raw_returns_the_route_response(monkeypatch):
    raw = _response([{"id": "1"}])

    async def fake_get_dataflows(auth, *, context=None, **kwargs):
        return raw

    monkeypatch.setattr(dataflow_routes_core, "get_dataflows", fake_get_dataflows)

    assert await DomoDataflows(auth=_StubAuth()).get(return_raw=True) is raw


def test_dataflows_defaults_to_an_empty_list():
    assert DomoDataflows(auth=_StubAuth()).dataflows == []


def test_constructs_with_dataflows():
    assert DomoDataflows(auth=_StubAuth(), dataflows=[]).dataflows == []


async def test_search_by_name_before_get_loads_then_searches(monkeypatch):
    async def fake_get_dataflows(auth, *, context=None, **kwargs):
        return _response([{"id": "1"}, {"id": "2"}])

    async def fake_get_dataflow_by_id(auth, dataflow_id, *, context=None, **kwargs):
        return _response({"id": dataflow_id, "name": f"flow {dataflow_id}"})

    monkeypatch.setattr(dataflow_routes_core, "get_dataflows", fake_get_dataflows)
    monkeypatch.setattr(
        dataflow_routes_core, "get_dataflow_by_id", fake_get_dataflow_by_id
    )

    found = await DomoDataflows(auth=_StubAuth()).search_by_name("flow 2", exact=True)

    assert found.id == "2"


def test_get_keeps_its_original_positional_order():
    params = list(inspect.signature(DomoDataflows.get).parameters)

    assert params[1:4] == ["return_raw", "debug_api", "session"]
