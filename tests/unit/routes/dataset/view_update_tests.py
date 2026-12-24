"""Tests for dataset-view + semantic-model UPDATE routes.

Behavior-level tests: assert the route targets the right endpoint and
builds the right request body. The HTTP layer (gd.get_data) is faked.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import dataset as dataset_routes
from domolibrary.routes.dataset import dataset_views as dataset_routes_dataset_views
from domolibrary.routes.dataset.exceptions import Dataset_CRUD_Error

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance",
    domo_access_token="fake-token",
)


def _fake_get_data(captured: dict, *, is_success: bool = True, status: int = 200):
    async def fake(**kwargs):
        captured.update(kwargs)
        response = {} if is_success else {"error": "update rejected"}
        return ResponseGetData(status=status, response=response, is_success=is_success)

    return fake


@pytest.mark.asyncio
async def test_update_view_issues_put_to_views_endpoint(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake_get_data(captured))

    await dataset_routes_dataset_views.update_view(
        auth=token_auth, view_id="VIEW123", schema={"dataSourceId": "VIEW123"}
    )

    assert captured["method"] == "PUT"
    assert captured["url"].endswith("/api/query/v1/views/VIEW123")


@pytest.mark.asyncio
async def test_update_view_wraps_schema_in_envelope(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake_get_data(captured))

    await dataset_routes_dataset_views.update_view(
        auth=token_auth,
        view_id="V",
        schema={"dataSourceId": "V"},
        data_source_name="My View",
    )

    body = captured["body"]
    assert body["dataSourceName"] == "My View"
    assert body["trigger"] == {}
    assert body["dataProviderType"] is None
    assert body["schema"] == {"dataSourceId": "V"}


@pytest.mark.asyncio
async def test_update_view_raises_on_failure(monkeypatch):
    monkeypatch.setattr(
        gd, "get_data", _fake_get_data({}, is_success=False, status=400)
    )

    with pytest.raises(Dataset_CRUD_Error):
        await dataset_routes_dataset_views.update_view(
            auth=token_auth, view_id="V", schema={}
        )


@pytest.mark.asyncio
async def test_update_semantic_model_issues_put_to_semantic_models_endpoint(
    monkeypatch,
):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake_get_data(captured))

    await dataset_routes_dataset_views.update_semantic_model(
        auth=token_auth, model_id="MODEL9", schema={"objects": {}, "relationships": []}
    )

    assert captured["method"] == "PUT"
    assert captured["url"].endswith("/api/query/v1/semantic-models/MODEL9")


@pytest.mark.asyncio
async def test_update_semantic_model_wraps_envelope(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake_get_data(captured))

    schema = {"objects": {}, "relationships": []}
    await dataset_routes_dataset_views.update_semantic_model(
        auth=token_auth,
        model_id="MODEL9",
        schema=schema,
        data_source_name="New Model",
        data_source_description="DomoStats Data Model",
        last_updated="2026-06-01T16:55:43.147+00:00",
    )

    body = captured["body"]
    assert body["dataSourceName"] == "New Model"
    assert body["dataSourceDescription"] == "DomoStats Data Model"
    assert body["lastUpdated"] == "2026-06-01T16:55:43.147+00:00"
    assert body["schema"] is schema
    assert body["cloudId"] == "domo"
    assert body["canEdit"] is True


@pytest.mark.asyncio
async def test_create_semantic_model_issues_post_to_semantic_models_endpoint(
    monkeypatch,
):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake_get_data(captured))

    await dataset_routes_dataset_views.create_semantic_model(
        auth=token_auth,
        data_source_name="My Model",
        schema={"objects": {}, "relationships": []},
    )

    assert captured["method"] == "POST"
    assert captured["url"].endswith("/api/query/v1/semantic-models")


@pytest.mark.asyncio
async def test_create_semantic_model_wraps_envelope(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake_get_data(captured))

    schema = {"objects": {}, "relationships": []}
    await dataset_routes_dataset_views.create_semantic_model(
        auth=token_auth,
        data_source_name="My Model",
        schema=schema,
        data_source_description="A test model",
    )

    body = captured["body"]
    assert body["dataSourceName"] == "My Model"
    assert body["dataSourceDescription"] == "A test model"
    assert body["schema"] is schema
    assert body["cloudId"] == "domo"


@pytest.mark.asyncio
async def test_create_semantic_model_raises_on_failure(monkeypatch):
    monkeypatch.setattr(
        gd, "get_data", _fake_get_data({}, is_success=False, status=400)
    )

    with pytest.raises(Dataset_CRUD_Error):
        await dataset_routes_dataset_views.create_semantic_model(
            auth=token_auth,
            data_source_name="My Model",
            schema={},
        )
