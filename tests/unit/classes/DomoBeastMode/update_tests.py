"""Unit tests for DomoBeastMode.update (delegates to routes.beastmode.update_beastmode)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoBeastMode.core import DomoBeastMode
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.beastmode import BeastMode_CRUD_Error, BeastMode_Locked_Error


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="t"
    )


def _res(success: bool, body: dict | None = None):
    res = MagicMock(spec=ResponseGetData)
    res.is_success = success
    res.response = body or {}
    res.status = 200 if success else 500
    return res


def _bm(auth, **kw):
    return DomoBeastMode(auth=auth, id="42", raw={}, name="Old", **kw)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_sends_put_and_refreshes_fields(mock_auth):
    bm = _bm(mock_auth)
    resp = {"id": "42", "name": "New", "expression": "SUM(`Sales`)", "locked": False}
    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as get_data:
        get_data.return_value = _res(True, resp)
        result = await bm.update(name="New", expression="SUM(`Sales`)")

    assert result is bm
    assert get_data.call_args_list[0].kwargs["method"] == "PUT"
    assert get_data.call_args_list[0].kwargs["url"].endswith("/template/42")
    assert get_data.call_args_list[0].kwargs["body"] == {
        "name": "New",
        "expression": "SUM(`Sales`)",
    }
    assert bm.name == "New"
    assert bm.raw == resp
    assert bm.Template.template.expression == "SUM(`Sales`)"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_only_sends_given_fields(mock_auth):
    bm = _bm(mock_auth)
    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as get_data:
        get_data.return_value = _res(True, {"id": "42", "name": "Renamed"})
        await bm.update(name="Renamed")

    assert get_data.call_args_list[0].kwargs["body"] == {"name": "Renamed"}


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_rejected_raises_route_error_and_keeps_fields(mock_auth):
    bm = _bm(mock_auth)
    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as get_data:
        get_data.return_value = _res(False)
        with pytest.raises(BeastMode_CRUD_Error):
            await bm.update(name="New")

    assert bm.name == "Old"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_locked_raises_named_error_without_calling_api(mock_auth):
    bm = _bm(mock_auth, locked=True)
    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as get_data:
        with pytest.raises(BeastMode_Locked_Error):
            await bm.update(name="New")

    get_data.assert_not_called()
    assert bm.name == "Old"


def _routes(put_res, get_body=None):
    """Patch get_data: PUT returns put_res, GET returns get_body."""

    async def fake(**kw):
        if kw["method"] == "PUT":
            return put_res
        return _res(True, get_body)

    return patch(
        "domolibrary.routes.beastmode.gd.get_data", new=AsyncMock(side_effect=fake)
    )


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize("body", [{"id": "42"}, None])
async def test_update_sparse_or_empty_put_response_refetches(mock_auth, body):
    bm = _bm(mock_auth)
    full = {"id": "42", "name": "New", "expression": "SUM(`Sales`)", "locked": False}
    with _routes(_res(True, body), full):
        result = await bm.update(name="New", expression="SUM(`Sales`)")

    assert result is bm
    assert bm.name == "New"
    assert bm.raw == full
    assert bm.Template.template.expression == "SUM(`Sales`)"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_server_lock_rejection_raises_locked_error(mock_auth):
    bm = _bm(mock_auth)
    rej = _res(False, {"message": "Function is locked"})
    rej.status = 403
    with _routes(rej):
        with pytest.raises(BeastMode_Locked_Error):
            await bm.update(name="New")

    assert bm.name == "Old"


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,body",
    [
        (400, {"locked": False, "message": "Invalid expression"}),
        (403, {"message": "Request blocked by policy"}),
    ],
)
async def test_update_non_lock_rejection_stays_generic_crud_error(
    mock_auth, status, body
):
    bm = _bm(mock_auth)
    rej = _res(False, body)
    rej.status = status
    with _routes(rej):
        with pytest.raises(BeastMode_CRUD_Error) as exc:
            await bm.update(name="New")

    assert not isinstance(exc.value, BeastMode_Locked_Error)
