"""The five collection classes that had no base are Managers: they construct from ``auth``
and their ``get()`` returns many entities of one type.

Routes are mocked at the route boundary; no Domo instance is contacted.
"""

import pytest

from domolibrary.base.entities import DomoManager
from domolibrary.classes.DomoBeastMode.core import DomoBeastMode
from domolibrary.classes.DomoBeastMode.manager import DomoBeastModes
from domolibrary.classes.DomoEverywhere.core import DomoEverywhere, DomoPublication
from domolibrary.classes.DomoPage.core import DomoPage
from domolibrary.classes.DomoPage.pages import DomoPages
from domolibrary.classes.DomoVariable.core import DomoVariable, DomoVariables
from domolibrary.classes.DomoWorkflow.core import DomoWorkflow, DomoWorkflows
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import (
    beastmode as beastmode_routes,
)
from domolibrary.routes import (
    page as page_routes,
)
from domolibrary.routes import (
    publish as publish_routes,
)
from domolibrary.routes import (
    workflows as workflow_routes,
)
from domolibrary.routes.page import core as page_routes_core
from domolibrary.routes.publish import publications as publish_routes_publications


class _StubAuth:
    domo_instance = "stub-instance"


def _response(body) -> ResponseGetData:
    return ResponseGetData(status=200, response=body, is_success=True)


@pytest.mark.parametrize(
    "collection_cls",
    [DomoPages, DomoWorkflows, DomoBeastModes, DomoVariables, DomoEverywhere],
)
def test_collection_is_a_manager_built_from_auth(collection_cls):
    auth = _StubAuth()

    collection = collection_cls(auth=auth)

    assert isinstance(collection, DomoManager)
    assert collection.auth is auth


async def test_pages_get_returns_every_page(monkeypatch):
    async def fake_get_pages_adminsummary(
        auth, search_title=None, page_parent_id=None, *, context=None, **kwargs
    ):
        return _response(
            [{"id": 11, "title": "Sales"}, {"pageId": 12, "pageTitle": "Ops"}]
        )

    monkeypatch.setattr(
        page_routes_core, "get_pages_adminsummary", fake_get_pages_adminsummary
    )

    pages = await DomoPages(auth=_StubAuth()).get()

    assert all(isinstance(p, DomoPage) for p in pages)
    assert [(p.id, p.title) for p in pages] == [(11, "Sales"), (12, "Ops")]


async def test_workflows_get_returns_every_workflow(monkeypatch):
    async def fake_list_workflows(auth, *, context=None, **kwargs):
        return _response([{"id": "wf-1", "name": "Nightly"}])

    monkeypatch.setattr(workflow_routes, "list_workflows", fake_list_workflows)

    workflows = await DomoWorkflows(auth=_StubAuth()).get()

    assert all(isinstance(w, DomoWorkflow) for w in workflows)
    assert [(w.id, w.name) for w in workflows] == [("wf-1", "Nightly")]


async def test_beastmodes_get_returns_every_beast_mode(monkeypatch):
    searched_with = []

    async def fake_search_beastmodes(auth, filters=None, *, context=None, **kwargs):
        searched_with.append(filters)
        return _response([{"id": 7, "name": "Profit"}, {"id": 8, "name": "Margin"}])

    monkeypatch.setattr(beastmode_routes, "search_beastmodes", fake_search_beastmodes)

    beast_modes = await DomoBeastModes(auth=_StubAuth()).get()

    assert all(isinstance(bm, DomoBeastMode) for bm in beast_modes)
    assert [(bm.id, bm.name) for bm in beast_modes] == [
        ("7", "Profit"),
        ("8", "Margin"),
    ]
    assert searched_with == [None]


async def test_beastmodes_get_takes_no_filters():
    with pytest.raises(TypeError):
        await DomoBeastModes(auth=_StubAuth()).get(filters=[{"field": "name"}])


async def test_variables_get_returns_every_variable(monkeypatch):
    async def fake_search_variables(
        auth, name=None, filters=None, *, context=None, **kwargs
    ):
        return _response([{"id": "100", "name": "Choose metric"}])

    monkeypatch.setattr(beastmode_routes, "search_variables", fake_search_variables)

    variables = await DomoVariables(auth=_StubAuth()).get()

    assert all(isinstance(v, DomoVariable) for v in variables)
    assert [(v.id, v.name) for v in variables] == [("100", "Choose metric")]


async def test_variables_get_takes_no_name_or_filters():
    with pytest.raises(TypeError):
        await DomoVariables(auth=_StubAuth()).get(name="Choose metric")


async def test_everywhere_get_returns_the_instances_publications(monkeypatch):
    async def fake_search_publications(auth, search_term=None, *, context=None, **kw):
        return _response([{"id": "pub-1"}])

    async def fake_get_publication_by_id(
        auth, publication_id, timeout_seconds=None, *, context=None, **kw
    ):
        return _response(
            {
                "id": publication_id,
                "name": "Quarterly",
                "description": "",
                "created": None,
                "content": {},
                "isV2": True,
            }
        )

    monkeypatch.setattr(
        publish_routes_publications, "search_publications", fake_search_publications
    )
    monkeypatch.setattr(
        publish_routes_publications, "get_publication_by_id", fake_get_publication_by_id
    )

    publications = await DomoEverywhere(auth=_StubAuth()).get()

    assert all(isinstance(p, DomoPublication) for p in publications)
    assert [(p.id, p.name) for p in publications] == [("pub-1", "Quarterly")]
