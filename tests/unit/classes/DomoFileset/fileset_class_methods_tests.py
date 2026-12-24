"""Class methods over the fileset routes: route patched, no network."""

from __future__ import annotations

from typing import Any

import pytest

from domolibrary.classes.DomoFileset import DomoFileset_Files, DomoFileset_Index
from domolibrary.client.context import RouteContext
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import filesets as fileset_routes


class _Parent:
    def __init__(self) -> None:
        self.auth = object()
        self.id = "fs-1"


def _files() -> DomoFileset_Files:
    return DomoFileset_Files.from_parent(_Parent())


def _index() -> DomoFileset_Index:
    return DomoFileset_Index.from_parent(_Parent())


def _patch(monkeypatch: pytest.MonkeyPatch, name: str, response: Any) -> list:
    calls: list = []

    async def fake(**kwargs: Any) -> ResponseGetData:
        calls.append(kwargs)
        return ResponseGetData(status=200, response=response, is_success=True)

    monkeypatch.setattr(fileset_routes, name, fake)
    return calls


@pytest.mark.asyncio
async def test_download_by_path_returns_bytes(monkeypatch):
    calls = _patch(monkeypatch, "download_fileset_file_by_path", b"abc")

    assert await _files().download_by_path("dir/a.md") == b"abc"
    assert calls[0]["fileset_id"] == "fs-1"
    assert calls[0]["path"] == "dir/a.md"
    assert calls[0]["auth"] is not None
    assert isinstance(calls[0]["context"], RouteContext)


@pytest.mark.asyncio
async def test_download_by_path_return_raw(monkeypatch):
    _patch(monkeypatch, "download_fileset_file_by_path", b"abc")

    res = await _files().download_by_path("a.md", return_raw=True)
    assert isinstance(res, ResponseGetData)


@pytest.mark.asyncio
async def test_download_by_path_passes_debug_api(monkeypatch):
    calls = _patch(monkeypatch, "download_fileset_file_by_path", b"")

    await _files().download_by_path("a.md", debug_api=True)
    assert calls[0]["context"].debug_api is True


@pytest.mark.asyncio
async def test_index_get_access_returns_response(monkeypatch):
    payload = {"fileSetAccess": []}
    calls = _patch(monkeypatch, "get_recall_index_access", payload)

    assert await _index().get_access("idx-9") == payload
    assert calls[0]["index_id"] == "idx-9"
    assert isinstance(calls[0]["context"], RouteContext)


@pytest.mark.asyncio
async def test_index_get_access_return_raw(monkeypatch):
    _patch(monkeypatch, "get_recall_index_access", {})

    res = await _index().get_access("idx-9", return_raw=True)
    assert isinstance(res, ResponseGetData)
