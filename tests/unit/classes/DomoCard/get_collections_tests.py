"""DomoCard.get_collections reaches the AppDb collections of the card's datastore.

The HTTP boundary is an httpx MockTransport handed in through the RouteContext
session, so the real route, AppDbCollections manager and entity builders run.
"""

import asyncio

import httpx
import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoAppDb import AppDbCollection
from domolibrary.classes.DomoCard.card_default import DomoCard_Default
from domolibrary.client.context import RouteContext

INSTANCE = "test-instance"
COLLECTION = {
    "id": "col-1",
    "name": "ddx_app_client_code",
    "createdOn": "2026-01-02T03:04:05.000Z",
    "updatedOn": "2026-02-03T04:05:06.000Z",
    "schema": {"columns": []},
}


def _session() -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/datastores/v1/collections/":
            return httpx.Response(200, json=[{"id": "col-1"}])
        if request.url.path == "/api/datastores/v1/collections/col-1":
            return httpx.Response(200, json=COLLECTION)
        return httpx.Response(404, json={"message": request.url.path})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client._crew_event_loop = asyncio.get_running_loop()
    return client


@pytest.fixture
def card():
    auth = dmda_token.DomoTokenAuth(domo_access_token="tok", domo_instance=INSTANCE)
    return DomoCard_Default(id="1", auth=auth, datastore_id="ds-1", raw={})


async def test_get_collections_returns_the_datastore_collections(card):
    context = RouteContext.build_context(session=_session())

    collections = await card.get_collections(context=context)

    assert [c.id for c in collections] == ["col-1"]
    assert isinstance(collections[0], AppDbCollection)
    assert card.domo_collections == collections


async def test_get_collections_return_raw_returns_the_response(card):
    context = RouteContext.build_context(session=_session())

    res = await card.get_collections(return_raw=True, context=context)

    assert res.response == [{"id": "col-1"}]
