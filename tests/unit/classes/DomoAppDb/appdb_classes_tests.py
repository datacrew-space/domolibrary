"""AppDb classes construct and fetch through their public interface.

The HTTP boundary is mocked with an httpx MockTransport handed in as the
session, so the real routes, response handling and entity builders run.
"""

import asyncio

import httpx
import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoAppDb import (
    AppDbCollection,
    AppDbCollections,
    AppDbDocument,
)

INSTANCE = "test-instance"
COLLECTION = {
    "id": "col-1",
    "name": "notes",
    "createdOn": "2026-01-02T03:04:05.000Z",
    "updatedOn": "2026-02-03T04:05:06.000Z",
    "schema": {"columns": []},
}
DOCUMENT = {
    "id": "doc-1",
    "collectionId": "col-1",
    "createdOn": "2026-01-02T03:04:05.000Z",
    "updatedOn": "2026-02-03T04:05:06.000Z",
    "content": {"title": "hello"},
}


def _session(routes: dict[str, object]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        body = routes.get(request.url.path)
        if body is None:
            return httpx.Response(404, json={"message": request.url.path})
        return httpx.Response(200, json=body)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client._crew_event_loop = asyncio.get_running_loop()
    return client


@pytest.fixture
def auth():
    return dmda_token.DomoTokenAuth(domo_access_token="tok", domo_instance=INSTANCE)


async def test_collection_constructs_from_api_payload(auth):
    collection = AppDbCollection.from_dict(auth=auth, obj=COLLECTION)

    assert (collection.id, collection.name) == ("col-1", "notes")
    assert collection.created_on_dt.year == 2026


async def test_collection_get_entity_by_id_fetches_the_collection(auth):
    session = _session({"/api/datastores/v1/collections/col-1": COLLECTION})

    collection = await AppDbCollection.get_entity_by_id(
        auth=auth, entity_id="col-1", session=session
    )

    assert collection.name == "notes"


def test_collection_display_url_points_at_the_collection(auth):
    collection = AppDbCollection.from_dict(auth=auth, obj=COLLECTION)

    assert (
        collection.display_url
        == "https://test-instance.domo.com/api/datastores/v1/collections/col-1"
    )


async def test_document_constructs_from_api_payload(auth):
    document = AppDbDocument.from_dict(
        auth=auth,
        content=DOCUMENT["content"],
        identity_columns=None,
        metadata=dict(DOCUMENT),
    )

    assert (document.id, document.collection_id) == ("doc-1", "col-1")
    assert document.content == {"title": "hello"}


async def test_document_get_entity_by_id_fetches_the_document(auth):
    session = _session(
        {"/api/datastores/v1/collections/col-1/documents/doc-1": DOCUMENT}
    )

    document = await AppDbDocument.get_entity_by_id(
        auth=auth, entity_id="doc-1", collection_id="col-1", session=session
    )

    assert document.content == {"title": "hello"}


async def test_document_refresh_reloads_content_from_its_collection(auth):
    session = _session(
        {"/api/datastores/v1/collections/col-1/documents/doc-1": DOCUMENT}
    )
    document = AppDbDocument(auth=auth, id="doc-1", collection_id="col-1")

    await document.refresh(session=session)

    assert document.content == {"title": "hello"}


def test_document_display_url_points_at_the_document(auth):
    document = AppDbDocument(auth=auth, id="doc-1", collection_id="col-1")

    assert document.display_url == (
        "https://test-instance.domo.com/api/datastores/v1/"
        "collections/col-1/documents/doc-1"
    )


async def test_collections_get_returns_and_stores_collections(auth):
    session = _session(
        {
            "/api/datastores/v1/collections/": [{"id": "col-1"}],
            "/api/datastores/v1/collections/col-1": COLLECTION,
        }
    )
    manager = AppDbCollections(auth=auth)

    collections = await manager.get(session=session)

    assert [c.name for c in collections] == ["notes"]
    assert manager.collections == collections


async def test_collections_get_rejects_return_raw(auth):
    with pytest.raises(TypeError, match="return_raw"):
        await AppDbCollections(auth=auth).get(return_raw=True)
