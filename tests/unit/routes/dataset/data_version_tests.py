"""Offline wiring tests for the dataset data-version routes and class methods.

Domo behaviour is proven live in
tests/integration/api_semantics/dataset_data_version_semantics_tests.py; these only pin
the request shape and the error mapping.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import dataset as dataset_routes
from domolibrary.routes.dataset import upload as dataset_routes_upload
from domolibrary.routes.dataset.exceptions import Dataset_CRUD_Error, Dataset_GET_Error

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)


def _fake(calls: list, *, response=None, status=200, is_success=True):
    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(status=status, response=response, is_success=is_success)

    return fake


async def test_list_data_versions_gets_the_v3_partitions_url_and_returns_untagged(
    monkeypatch,
):
    versions = [
        {"partitionId": "2025-01", "dataId": 2},
        {"partitionId": None, "dataId": 1},
    ]
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response=versions))

    res = await dataset_routes_upload.list_data_versions(
        auth=token_auth, dataset_id="ds1"
    )

    assert calls[0]["method"] == "GET"
    assert calls[0]["url"].endswith("/api/data/v3/datasources/ds1/partitions")
    assert res.response == versions


async def test_list_data_versions_raises_get_error_on_failure(monkeypatch):
    monkeypatch.setattr(
        gd, "get_data", _fake([], response="boom", status=500, is_success=False)
    )

    with pytest.raises(Dataset_GET_Error):
        await dataset_routes_upload.list_data_versions(
            auth=token_auth, dataset_id="ds1"
        )


async def test_delete_data_version_deletes_the_data_id_path_segment(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response=""))

    await dataset_routes_upload.delete_data_version(
        auth=token_auth, dataset_id="ds1", data_id=1
    )

    assert calls[0]["method"] == "DELETE"
    assert calls[0]["url"].endswith("/api/query/v1/datasources/ds1/1")


@pytest.mark.parametrize("bad", ["1", 1.5, True, None])
async def test_delete_data_version_rejects_non_int_ids_before_any_request(
    monkeypatch, bad
):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    with pytest.raises(ValueError):
        await dataset_routes_upload.delete_data_version(
            auth=token_auth, dataset_id="ds1", data_id=bad
        )
    assert calls == []


async def test_delete_data_version_raises_crud_error_on_failure(monkeypatch):
    monkeypatch.setattr(
        gd, "get_data", _fake([], response="no", status=400, is_success=False)
    )

    with pytest.raises(Dataset_CRUD_Error):
        await dataset_routes_upload.delete_data_version(
            auth=token_auth, dataset_id="ds1", data_id=1
        )
