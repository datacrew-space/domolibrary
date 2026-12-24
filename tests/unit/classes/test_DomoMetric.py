r"""
Unit tests for DomoMetric entity class and DomoMetrics manager.

Tests are unit-level (no real Domo credentials required) — route calls are mocked.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from domolibrary.client.response import ResponseGetData


def _make_auth(instance: str = "test-instance") -> MagicMock:
    auth = MagicMock()
    auth.domo_instance = instance
    return auth


def _make_response(is_success: bool, response, status: int = 200) -> ResponseGetData:
    return ResponseGetData(status=status, response=response, is_success=is_success)


# ---------------------------------------------------------------------------
# DomoMetric.from_dict
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_from_dict_maps_fields():
    """from_dict maps id, name, owner_id and stores raw."""
    from domolibrary.classes.DomoMetric import DomoMetric

    auth = _make_auth()
    obj = {"id": "m123", "name": "Revenue", "ownerId": "u456"}
    metric = DomoMetric.from_dict(auth=auth, obj=obj)

    assert metric.id == "m123"
    assert metric.name == "Revenue"
    assert metric.owner_id == "u456"
    assert metric.raw == obj


@pytest.mark.unit
def test_from_dict_handles_missing_optional_fields():
    """from_dict accepts objects with no optional fields."""
    from domolibrary.classes.DomoMetric import DomoMetric

    auth = _make_auth()
    obj = {"id": "m1"}
    metric = DomoMetric.from_dict(auth=auth, obj=obj)

    assert metric.id == "m1"
    assert metric.name is None
    assert metric.owner_id is None


# ---------------------------------------------------------------------------
# DomoMetric.display_url
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_display_url_contains_id_and_instance():
    """display_url includes both the instance and metric id."""
    from domolibrary.classes.DomoMetric import DomoMetric

    auth = _make_auth("myco")
    metric = DomoMetric(auth=auth, id="m999", raw={})

    assert "myco" in metric.display_url
    assert "m999" in metric.display_url


# ---------------------------------------------------------------------------
# DomoMetric.update_owner
# ---------------------------------------------------------------------------


@pytest.mark.unit
async def test_update_owner_delegates_to_route_and_mutates_self():
    """update_owner calls the route and updates owner_id on the instance."""
    from domolibrary.classes.DomoMetric import DomoMetric

    auth = _make_auth()
    metric = DomoMetric(auth=auth, id="m1", raw={}, owner_id="u_old")

    mock_res = _make_response(is_success=True, response={})

    with patch(
        "domolibrary.routes.metrics.update_metric_owner",
        new_callable=AsyncMock,
        return_value=mock_res,
    ):
        result = await metric.update_owner(to_user_id="u_new")

    assert result is metric
    assert metric.owner_id == "u_new"


# ---------------------------------------------------------------------------
# DomoMetrics.get
# ---------------------------------------------------------------------------


@pytest.mark.unit
async def test_metrics_manager_get_returns_domo_metric_list():
    """DomoMetrics.get() deserializes results into DomoMetric instances."""
    from domolibrary.classes.DomoMetric import DomoMetric, DomoMetrics

    auth = _make_auth()
    mock_res = _make_response(
        is_success=True,
        response=[{"id": "m1", "name": "A"}, {"id": "m2", "name": "B"}],
    )

    with patch(
        "domolibrary.routes.metrics.get_metrics",
        new_callable=AsyncMock,
        return_value=mock_res,
    ):
        manager = DomoMetrics(auth=auth)
        metrics = await manager.get()

    assert len(metrics) == 2
    assert all(isinstance(m, DomoMetric) for m in metrics)
    assert metrics[0].id == "m1"
    assert metrics[1].id == "m2"


@pytest.mark.unit
async def test_metrics_manager_get_return_raw():
    """DomoMetrics.get(return_raw=True) returns the raw ResponseGetData."""
    from domolibrary.classes.DomoMetric import DomoMetrics

    auth = _make_auth()
    mock_res = _make_response(is_success=True, response=[{"id": "m1"}])

    with patch(
        "domolibrary.routes.metrics.get_metrics",
        new_callable=AsyncMock,
        return_value=mock_res,
    ):
        manager = DomoMetrics(auth=auth)
        result = await manager.get(return_raw=True)

    assert isinstance(result, ResponseGetData)


# ---------------------------------------------------------------------------
# DomoMetrics.get_owned_by
# ---------------------------------------------------------------------------


@pytest.mark.unit
async def test_metrics_manager_get_owned_by_passes_user_id():
    """DomoMetrics.get_owned_by delegates to get_owned_metrics with user_id."""
    from domolibrary.classes.DomoMetric import DomoMetric, DomoMetrics

    auth = _make_auth()
    mock_res = _make_response(
        is_success=True,
        response=[{"id": "m3", "name": "C", "ownerId": "u77"}],
    )

    with patch(
        "domolibrary.routes.metrics.get_owned_metrics",
        new_callable=AsyncMock,
        return_value=mock_res,
    ) as mock_route:
        manager = DomoMetrics(auth=auth)
        metrics = await manager.get_owned_by(user_id="u77")

    mock_route.assert_called_once()
    call_kwargs = mock_route.call_args.kwargs
    assert call_kwargs["user_id"] == "u77"
    assert len(metrics) == 1
    assert isinstance(metrics[0], DomoMetric)


# ---------------------------------------------------------------------------
# DomoMetrics.transfer_all
# ---------------------------------------------------------------------------


@pytest.mark.unit
async def test_metrics_manager_transfer_all_delegates_to_route():
    """DomoMetrics.transfer_all delegates to transfer_metrics route."""
    from domolibrary.classes.DomoMetric import DomoMetrics

    auth = _make_auth()
    mock_res = _make_response(
        is_success=True,
        response={"transferred": 3, "from_user_id": "u1", "to_user_id": "u2"},
    )

    with patch(
        "domolibrary.routes.metrics.transfer_metrics",
        new_callable=AsyncMock,
        return_value=mock_res,
    ) as mock_route:
        manager = DomoMetrics(auth=auth)
        result = await manager.transfer_all(from_user_id="u1", to_user_id="u2")

    mock_route.assert_called_once()
    call_kwargs = mock_route.call_args.kwargs
    assert call_kwargs["from_user_id"] == "u1"
    assert call_kwargs["to_user_id"] == "u2"
    assert result.response["transferred"] == 3
