r"""
Unit tests for metrics routes.

Tests cover: get_metrics, get_owned_metrics, update_metric_owner, transfer_metrics.
All tests are unit tests (no real Domo credentials required) — API calls are mocked.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from domolibrary.client.response import ResponseGetData
from domolibrary.routes.metrics import (
    Metric_CRUD_Error,
    Metric_GET_Error,
    get_metrics,
    get_owned_metrics,
    transfer_metrics,
    update_metric_owner,
)


def _make_auth(instance: str = "test-instance") -> MagicMock:
    auth = MagicMock()
    auth.domo_instance = instance
    return auth


def _make_response(is_success: bool, response, status: int = 200) -> ResponseGetData:
    return ResponseGetData(status=status, response=response, is_success=is_success)


# ---------------------------------------------------------------------------
# get_metrics
# ---------------------------------------------------------------------------


@pytest.mark.unit
async def test_get_metrics_success():
    """get_metrics returns the response on success."""
    auth = _make_auth()
    mock_res = _make_response(
        is_success=True, response=[{"id": "m1", "name": "Revenue"}]
    )

    with patch(
        "domolibrary.client.get_data.get_data",
        new_callable=AsyncMock,
        return_value=mock_res,
    ):
        res = await get_metrics(auth=auth)

    assert res.is_success
    assert res.response == [{"id": "m1", "name": "Revenue"}]


@pytest.mark.unit
async def test_get_metrics_passes_custom_filter_body():
    """get_metrics forwards a caller-supplied filter body verbatim."""
    auth = _make_auth()
    mock_res = _make_response(is_success=True, response=[])

    custom_body = {"filters": {"OWNER": ["u1"]}, "limit": 50, "offset": 0}
    captured = {}

    async def fake_get_data(auth, url, method, body=None, context=None, **kw):
        captured["body"] = body
        return mock_res

    with patch("domolibrary.client.get_data.get_data", side_effect=fake_get_data):
        await get_metrics(auth=auth, filter_body=custom_body)

    assert captured["body"] == custom_body


@pytest.mark.unit
async def test_get_metrics_uses_default_body_when_none():
    """get_metrics sends a complete default body when filter_body is not supplied."""
    auth = _make_auth()
    mock_res = _make_response(is_success=True, response=[])
    captured = {}

    async def fake_get_data(auth, url, method, body=None, context=None, **kw):
        captured["body"] = body
        return mock_res

    with patch("domolibrary.client.get_data.get_data", side_effect=fake_get_data):
        await get_metrics(auth=auth)

    assert "orderBy" in captured["body"]
    assert "limit" in captured["body"]
    assert captured["body"]["filters"] == {}


@pytest.mark.unit
async def test_get_metrics_raises_on_failure():
    """get_metrics raises Metric_GET_Error when the API call fails."""
    auth = _make_auth()
    mock_res = _make_response(is_success=False, response="Forbidden", status=403)

    with patch(
        "domolibrary.client.get_data.get_data",
        new_callable=AsyncMock,
        return_value=mock_res,
    ):
        with pytest.raises(Metric_GET_Error):
            await get_metrics(auth=auth)


# ---------------------------------------------------------------------------
# get_owned_metrics
# ---------------------------------------------------------------------------


@pytest.mark.unit
async def test_get_owned_metrics_sends_owner_filter():
    """get_owned_metrics sets the OWNER filter in the request body."""
    auth = _make_auth()
    mock_res = _make_response(
        is_success=True, response=[{"id": "m2", "name": "Cost", "ownerId": "u99"}]
    )
    captured = {}

    async def fake_get_data(auth, url, method, body=None, context=None, **kw):
        captured["body"] = body
        return mock_res

    with patch("domolibrary.client.get_data.get_data", side_effect=fake_get_data):
        res = await get_owned_metrics(auth=auth, user_id="u99")

    assert res.is_success
    assert captured["body"]["filters"] == {"OWNER": ["u99"]}


@pytest.mark.unit
async def test_get_owned_metrics_raises_on_failure():
    """get_owned_metrics raises Metric_GET_Error when the API call fails."""
    auth = _make_auth()
    mock_res = _make_response(is_success=False, response="Not Found", status=404)

    with patch(
        "domolibrary.client.get_data.get_data",
        new_callable=AsyncMock,
        return_value=mock_res,
    ):
        with pytest.raises(Metric_GET_Error):
            await get_owned_metrics(auth=auth, user_id="u99")


# ---------------------------------------------------------------------------
# update_metric_owner
# ---------------------------------------------------------------------------


@pytest.mark.unit
async def test_update_metric_owner_uses_post_and_correct_url():
    """update_metric_owner sends POST to the owner-transfer endpoint."""
    auth = _make_auth()
    mock_res = _make_response(is_success=True, response={})
    captured = {}

    async def fake_get_data(auth, url, method, body=None, context=None, **kw):
        captured["url"] = url
        captured["method"] = method
        return mock_res

    with patch("domolibrary.client.get_data.get_data", side_effect=fake_get_data):
        res = await update_metric_owner(auth=auth, metric_id="m1", to_user_id="u2")

    assert res.is_success
    assert "m1" in captured["url"]
    assert "u2" in captured["url"]
    assert captured["method"] == "POST"


@pytest.mark.unit
async def test_update_metric_owner_raises_on_failure():
    """update_metric_owner raises Metric_CRUD_Error when the API call fails."""
    auth = _make_auth()
    mock_res = _make_response(is_success=False, response="Unauthorized", status=401)

    with patch(
        "domolibrary.client.get_data.get_data",
        new_callable=AsyncMock,
        return_value=mock_res,
    ):
        with pytest.raises(Metric_CRUD_Error):
            await update_metric_owner(auth=auth, metric_id="m1", to_user_id="u2")


# ---------------------------------------------------------------------------
# transfer_metrics
# ---------------------------------------------------------------------------


@pytest.mark.unit
async def test_transfer_metrics_calls_update_for_each_owned_metric():
    """transfer_metrics calls update_metric_owner for each owned metric."""
    auth = _make_auth()

    owned_res = _make_response(
        is_success=True,
        response=[{"id": "m1", "name": "Revenue"}, {"id": "m2", "name": "Cost"}],
    )
    transfer_res = _make_response(is_success=True, response={})

    transferred_ids = []

    async def fake_update_owner(auth, metric_id, to_user_id, context=None, **kw):
        transferred_ids.append(metric_id)
        return transfer_res

    with (
        patch(
            "domolibrary.routes.metrics.get_owned_metrics",
            new_callable=AsyncMock,
            return_value=owned_res,
        ),
        patch(
            "domolibrary.routes.metrics.update_metric_owner",
            side_effect=fake_update_owner,
        ),
    ):
        res = await transfer_metrics(auth=auth, from_user_id="u1", to_user_id="u2")

    assert res.response["transferred"] == 2
    assert res.response["from_user_id"] == "u1"
    assert res.response["to_user_id"] == "u2"
    assert set(transferred_ids) == {"m1", "m2"}


@pytest.mark.unit
async def test_transfer_metrics_empty_owned_returns_zero():
    """transfer_metrics with no owned metrics returns transferred=0 and skips updates."""
    auth = _make_auth()
    owned_res = _make_response(is_success=True, response=[])

    with (
        patch(
            "domolibrary.routes.metrics.get_owned_metrics",
            new_callable=AsyncMock,
            return_value=owned_res,
        ),
        patch("domolibrary.routes.metrics.update_metric_owner") as mock_update,
    ):
        res = await transfer_metrics(auth=auth, from_user_id="u1", to_user_id="u2")

    mock_update.assert_not_called()
    assert res.response["transferred"] == 0
