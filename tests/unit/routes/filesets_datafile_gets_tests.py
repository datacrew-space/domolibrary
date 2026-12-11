"""Mocked unit tests for the fileset path-download, data-file and recall-access GETs.

No network: ``gd.get_data`` and ``gd._create_httpx_session`` are replaced.
Response shapes are unverified against a live Domo.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import filesets as fs

auth = dmda_token.DomoTokenAuth(domo_instance="test-instance", domo_access_token="t")
BASE = "https://test-instance.domo.com"


def _fake_get_data(calls: list[dict[str, Any]], status: int = 200) -> Any:
    async def fake(**kwargs: Any) -> ResponseGetData:
        calls.append(kwargs)
        return ResponseGetData(
            status=status, response={}, is_success=200 <= status < 300
        )

    return fake


# (callable, kwargs, expected URL suffix)
JSON_CASES = [
    (
        fs.get_data_file_revision,
        {"file_id": "f1", "revision_id": "r1"},
        "/data/v1/data-files/f1/revisions/r1",
    ),
    (
        fs.get_data_file_revision_details,
        {"file_id": "f1", "revision_id": "r1"},
        "/data/v1/data-files/f1/revisions/r1/details",
    ),
    (
        fs.get_data_file_details,
        {"file_id": "f1"},
        "/data/v1/data-files/f1/details",
    ),
    (
        fs.get_recall_index_access,
        {"index_id": "idx"},
        "/api/recall/v1/indexes/idx/access",
    ),
]


@pytest.mark.parametrize(("fn", "kwargs", "suffix"), JSON_CASES)
@pytest.mark.asyncio
async def test_url_and_method(monkeypatch, fn, kwargs, suffix):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake_get_data(calls))
    await fn(auth=auth, **kwargs)
    assert calls[0]["method"] == "GET"
    assert calls[0]["url"] == f"{BASE}{suffix}"


@pytest.mark.parametrize(("fn", "kwargs", "suffix"), JSON_CASES)
@pytest.mark.asyncio
async def test_non_2xx_raises(monkeypatch, fn, kwargs, suffix):
    monkeypatch.setattr(gd, "get_data", _fake_get_data([], status=404))
    with pytest.raises(fs.Fileset_GET_Error):
        await fn(auth=auth, **kwargs)


@pytest.mark.asyncio
async def test_details_expand_only_sent_when_given(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake_get_data(calls))
    await fs.get_data_file_details(auth=auth, file_id="f1")
    await fs.get_data_file_details(auth=auth, file_id="f1", expand="revisions")
    assert not calls[0].get("params")
    assert calls[1]["params"] == {"expand": "revisions"}


class _FakeSession:
    def __init__(self, response: httpx.Response, calls: list[dict[str, Any]]):
        self._response = response
        self._calls = calls

    async def request(self, **kwargs: Any) -> httpx.Response:
        self._calls.append(kwargs)
        return self._response

    async def aclose(self) -> None:
        return None


def _patch_session(monkeypatch, status: int, content: bytes = b"data") -> list:
    calls: list = []
    request = httpx.Request("GET", f"{BASE}/x")
    response = httpx.Response(status, content=content, request=request)
    monkeypatch.setattr(
        gd,
        "_create_httpx_session",
        lambda **_: (_FakeSession(response, calls), True),
    )
    return calls


@pytest.mark.asyncio
async def test_path_download_url_method_params_and_bytes(monkeypatch):
    calls = _patch_session(monkeypatch, 200, b"\x00\x01bytes")
    res = await fs.download_fileset_file_by_path(
        auth=auth, fileset_id="fs1", path="dir/a.md"
    )
    assert calls[0]["method"] == "GET"
    assert calls[0]["url"] == f"{BASE}/api/files/v1/filesets/fs1/path/download"
    assert calls[0]["params"] == {"path": "dir/a.md"}
    assert res.response == b"\x00\x01bytes"


@pytest.mark.asyncio
async def test_path_download_non_2xx_raises(monkeypatch):
    _patch_session(monkeypatch, 404)
    with pytest.raises(fs.Fileset_GET_Error):
        await fs.download_fileset_file_by_path(auth=auth, fileset_id="fs1", path="a.md")
