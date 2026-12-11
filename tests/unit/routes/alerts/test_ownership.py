from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import alerts as alert_routes
from domolibrary.routes.alerts import ownership
from domolibrary.routes.alerts import ownership as alert_routes_ownership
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
async def test_get_owned_alerts(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(
        gd, "get_data", _fake(captured, response=[{"id": 1, "owner": 99}])
    )

    res = await alert_routes_ownership.get_owned_alerts(auth=token_auth, user_id=99)

    assert captured["method"] == "GET"
    assert captured["url"].endswith("/api/social/v4/alerts")
    assert captured["params"] == {"ownerId": 99, "limit": 50, "offset": 0}
    assert res.response == [{"id": 1, "owner": 99}]


@pytest.mark.asyncio
async def test_get_owned_alerts_raises_on_failure(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(
        gd,
        "get_data",
        _fake(captured, response="Forbidden", is_success=False, status=403),
    )

    with pytest.raises(Alert_GET_Error):
        await alert_routes_ownership.get_owned_alerts(auth=token_auth, user_id=99)


@pytest.mark.asyncio
async def test_update_alert_owner(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={"id": 42}))

    await alert_routes_ownership.update_alert_owner(
        auth=token_auth, alert_id="42", to_user_id=77
    )

    assert captured["method"] == "PATCH"
    assert captured["url"].endswith("/api/social/v4/alerts/42")
    assert captured["body"] == {"id": 42, "owner": 77}


@pytest.mark.asyncio
async def test_update_alert_owner_raises_on_failure(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(
        gd,
        "get_data",
        _fake(captured, response="Bad Request", is_success=False, status=400),
    )

    with pytest.raises(Alert_CRUD_Error):
        await alert_routes_ownership.update_alert_owner(
            auth=token_auth, alert_id="42", to_user_id=77
        )


@pytest.mark.asyncio
async def test_transfer_alerts_updates_each_owned_alert(monkeypatch):
    owned = [{"id": 1, "owner": 5}, {"id": 2, "owner": 5}]
    update_calls: list[dict] = []

    async def fake_get_owned_alerts(**kwargs):
        return ResponseGetData(status=200, response=owned, is_success=True)

    async def fake_update_alert_owner(**kwargs):
        update_calls.append(kwargs)
        return ResponseGetData(status=200, response={}, is_success=True)

    monkeypatch.setattr(ownership, "get_owned_alerts", fake_get_owned_alerts)
    monkeypatch.setattr(ownership, "update_alert_owner", fake_update_alert_owner)

    results = await ownership.transfer_alerts(
        auth=token_auth, from_user_id=5, to_user_id=99
    )

    assert len(results) == 2
    assert [c["alert_id"] for c in update_calls] == ["1", "2"]
    assert all(c["to_user_id"] == 99 for c in update_calls)


@pytest.mark.asyncio
async def test_transfer_alerts_no_owned_alerts_is_noop(monkeypatch):
    update_calls: list[dict] = []

    async def fake_get_owned_alerts(**kwargs):
        return ResponseGetData(status=200, response=[], is_success=True)

    async def fake_update_alert_owner(**kwargs):
        update_calls.append(kwargs)
        return ResponseGetData(status=200, response={}, is_success=True)

    monkeypatch.setattr(ownership, "get_owned_alerts", fake_get_owned_alerts)
    monkeypatch.setattr(ownership, "update_alert_owner", fake_update_alert_owner)

    results = await ownership.transfer_alerts(
        auth=token_auth, from_user_id=5, to_user_id=99
    )

    assert results == []
    assert update_calls == []
