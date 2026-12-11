"""The shared publish request helper builds the URL, forwards options and raises (#1577)."""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.publish._request import publish_request
from domolibrary.routes.publish.exceptions import CRUD_Publish_Error, GET_Publish_Error

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)


def _fake(captured: dict, *, is_success=True, status=200):
    async def fake(**kwargs):
        captured.update(kwargs)
        return ResponseGetData(status=status, response={}, is_success=is_success)

    return fake


@pytest.mark.unit
@pytest.mark.asyncio
async def test_builds_publish_v2_url_and_defaults_to_get(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured))

    await publish_request(token_auth, "publication/pub-1")

    assert captured["method"] == "GET"
    assert (
        captured["url"]
        == "https://test-instance.domo.com/api/publish/v2/publication/pub-1"
    )
    assert "body" not in captured
    assert "params" not in captured
    assert "timeout_seconds" not in captured


@pytest.mark.unit
@pytest.mark.asyncio
async def test_forwards_params_body_timeout_and_method(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured))

    await publish_request(
        token_auth,
        "subscriptions/invites",
        method="POST",
        body={"a": 1},
        params={"limit": 5},
        timeout_seconds=30,
    )

    assert captured["method"] == "POST"
    assert captured["body"] == {"a": 1}
    assert captured["params"] == {"limit": 5}
    assert captured["timeout_seconds"] == 30


@pytest.mark.unit
@pytest.mark.asyncio
async def test_failure_raises_the_requested_error(monkeypatch):
    monkeypatch.setattr(gd, "get_data", _fake({}, is_success=False, status=500))

    with pytest.raises(GET_Publish_Error):
        await publish_request(token_auth, "x")
    with pytest.raises(CRUD_Publish_Error):
        await publish_request(token_auth, "x", method="PUT", error=CRUD_Publish_Error)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_return_raw_returns_failed_response(monkeypatch):
    monkeypatch.setattr(gd, "get_data", _fake({}, is_success=False, status=500))

    res = await publish_request(token_auth, "x", return_raw=True)

    assert not res.is_success
