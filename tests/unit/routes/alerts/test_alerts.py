from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import alerts as alert_routes
from domolibrary.routes.alerts import core as alert_routes_core
from domolibrary.routes.alerts import crud as alert_routes_crud
from domolibrary.routes.alerts.exceptions import Alert_CRUD_Error, Alert_GET_Error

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
async def test_list_alerts(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response=[{"id": "1"}]))

    res = await alert_routes_core.list_alerts(auth=token_auth)

    assert captured["method"] == "GET"
    assert captured["url"].endswith("/api/social/v4/alerts")
    assert captured["params"] == {"all": True, "fields": "all"}
    assert res.response == [{"id": "1"}]


@pytest.mark.asyncio
async def test_get_alert(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={"id": "A1"}))

    res = await alert_routes_core.get_alert(auth=token_auth, alert_id="A1")

    assert captured["method"] == "GET"
    assert captured["url"].endswith("/api/social/v4/alerts/A1")
    assert res.response == {"id": "A1"}


@pytest.mark.asyncio
async def test_get_alert_raises_on_failure(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(
        gd,
        "get_data",
        _fake(captured, response="Not Found", is_success=False, status=404),
    )

    with pytest.raises(Alert_GET_Error):
        await alert_routes_core.get_alert(auth=token_auth, alert_id="missing")


@pytest.mark.asyncio
async def test_get_alert_evaluations(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response=[{"status": "OK"}]))

    res = await alert_routes_core.get_alert_evaluations(auth=token_auth, alert_id="A1")

    assert captured["method"] == "GET"
    assert captured["url"].endswith("/api/social/v4/alerts/A1/evaluations")
    assert res.response == [{"status": "OK"}]


@pytest.mark.asyncio
async def test_create_alert(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={"id": "A2"}))

    body = {"name": "New Alert"}
    res = await alert_routes_crud.create_alert(auth=token_auth, body=body)

    assert captured["method"] == "POST"
    assert captured["url"].endswith("/api/social/v4/alerts")
    assert captured["body"] == body
    assert res.response == {"id": "A2"}


@pytest.mark.asyncio
async def test_update_alert(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={"id": "A1"}))

    body = {"name": "Renamed"}
    await alert_routes_crud.update_alert(auth=token_auth, alert_id="A1", body=body)

    assert captured["method"] == "PATCH"
    assert captured["url"].endswith("/api/social/v4/alerts/A1")
    assert captured["body"] == body


@pytest.mark.asyncio
async def test_update_alert_rules(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={"id": "A1"}))

    body = {"rules": []}
    await alert_routes_crud.update_alert_rules(
        auth=token_auth, alert_id="A1", body=body
    )

    assert captured["method"] == "PUT"
    assert captured["url"].endswith("/api/social/v4/alerts/A1")
    assert captured["body"] == body


@pytest.mark.asyncio
async def test_update_alert_message_template(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={"id": "A1"}))

    body = {"message": "hi"}
    await alert_routes_crud.update_alert_message_template(
        auth=token_auth, alert_id="A1", body=body
    )

    assert captured["method"] == "PUT"
    assert captured["url"].endswith("/api/social/v4/alerts/A1/message-template")
    assert captured["body"] == body


@pytest.mark.asyncio
async def test_delete_alert(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={}))

    await alert_routes_crud.delete_alert(auth=token_auth, alert_id="A1")

    assert captured["method"] == "DELETE"
    assert captured["url"].endswith("/api/social/v4/alerts/A1")


@pytest.mark.asyncio
async def test_delete_alert_raises_on_failure(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(
        gd, "get_data", _fake(captured, response="error", is_success=False, status=500)
    )

    with pytest.raises(Alert_CRUD_Error):
        await alert_routes_crud.delete_alert(auth=token_auth, alert_id="A1")


@pytest.mark.asyncio
async def test_share_alert(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={"shared": True}))

    body = {"userIds": [1, 2]}
    res = await alert_routes_crud.share_alert(auth=token_auth, alert_id="A1", body=body)

    assert captured["method"] == "POST"
    assert captured["url"].endswith("/api/social/v4/alerts/A1/share")
    assert captured["body"] == body
    assert res.response == {"shared": True}
