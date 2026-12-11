"""Tests for added dataset/view admin routes:
update_dataset_properties, get_datasets_by_ids, query_view_preview.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import dataset as dataset_routes
from domolibrary.routes.dataset import core as dataset_routes_core

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)


def _fake(captured: dict, *, response=None, is_success=True, status=200):
    async def fake(**kwargs):
        captured.update(kwargs)
        return ResponseGetData(
            status=status,
            response=response if response is not None else {},
            is_success=is_success,
        )

    return fake


@pytest.mark.asyncio
async def test_update_dataset_properties(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured))

    await dataset_routes_core.update_dataset_properties(
        auth=token_auth, dataset_id="D1", name="New Name", description="Desc"
    )

    assert captured["method"] == "PUT"
    assert captured["url"].endswith("/api/data/v3/datasources/D1/properties")
    assert captured["body"] == {
        "dataSourceName": "New Name",
        "dataSourceDescription": "Desc",
    }


@pytest.mark.asyncio
async def test_get_datasets_by_ids_unwraps_datasources(monkeypatch):
    captured: dict = {}
    # API returns {"dataSources": [...], "_metaData": {...}}
    monkeypatch.setattr(
        gd,
        "get_data",
        _fake(captured, response={"dataSources": [{"id": "a"}], "_metaData": {}}),
    )

    res = await dataset_routes_core.get_datasets_by_ids(
        auth=token_auth, dataset_ids=["a", "b"]
    )

    assert captured["method"] == "POST"
    assert captured["url"].endswith("/api/data/v3/datasources/bulk")
    assert captured["body"] == ["a", "b"]
    assert captured["params"]["includePrivate"] == "true"
    assert res.response == [{"id": "a"}]  # unwrapped from dataSources
