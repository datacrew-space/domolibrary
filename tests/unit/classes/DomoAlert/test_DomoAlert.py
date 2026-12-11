"""
Unit tests for DomoAlert entity class and DomoAlerts manager.

Tests from_dict, display_url, get_by_id, update_owner, and DomoAlerts.get /
transfer_to_user without making real API calls.
"""

from unittest.mock import MagicMock, patch

import pytest

from domolibrary.classes.DomoAlert import DomoAlert, DomoAlerts
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import alerts as alert_routes
from domolibrary.routes.alerts import core as alert_routes_core
from domolibrary.routes.alerts import ownership as alert_routes_ownership

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_auth():
    auth = MagicMock()
    auth.domo_instance = "test-instance"
    return auth


@pytest.fixture
def alert_dict():
    return {
        "id": 42,
        "name": "Revenue Drop",
        "owner": 99,
        "enabled": True,
    }


def _make_res(*, is_success: bool, status: int = 200, response=None) -> ResponseGetData:
    return ResponseGetData(status=status, response=response, is_success=is_success)


# ---------------------------------------------------------------------------
# DomoAlert.from_dict
# ---------------------------------------------------------------------------


def test_from_dict_basic(mock_auth, alert_dict):
    """from_dict maps id, name, owner_id, and stores raw."""
    alert = DomoAlert.from_dict(auth=mock_auth, obj=alert_dict)

    assert alert.id == "42"
    assert alert.name == "Revenue Drop"
    assert alert.owner_id == "99"
    assert alert.raw == alert_dict
    assert alert.auth is mock_auth


def test_from_dict_id_is_string(mock_auth, alert_dict):
    """id must always be a string regardless of API integer."""
    alert = DomoAlert.from_dict(auth=mock_auth, obj=alert_dict)
    assert isinstance(alert.id, str)


def test_from_dict_missing_optional_fields_are_none(mock_auth):
    """from_dict handles minimal dicts gracefully."""
    alert = DomoAlert.from_dict(auth=mock_auth, obj={"id": 1})
    assert alert.id == "1"
    assert alert.name is None
    assert alert.owner_id is None


# ---------------------------------------------------------------------------
# DomoAlert.display_url
# ---------------------------------------------------------------------------


def test_display_url_contains_instance_and_id(mock_auth, alert_dict):
    """display_url must embed domo_instance and alert id."""
    alert = DomoAlert.from_dict(auth=mock_auth, obj=alert_dict)
    url = alert.display_url
    assert "test-instance" in url
    assert "42" in url
    assert url.startswith("https://")


# ---------------------------------------------------------------------------
# DomoAlert.get_by_id
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_by_id_returns_entity(mock_auth, alert_dict):
    """get_by_id must delegate to the get_alert route and return a DomoAlert."""
    res = _make_res(is_success=True, response=alert_dict)

    with patch.object(alert_routes_core, "get_alert", return_value=res) as mock_get:
        alert = await DomoAlert.get_by_id(auth=mock_auth, alert_id=42)

        mock_get.assert_called_once()
        assert mock_get.call_args.kwargs["alert_id"] == "42"

    assert isinstance(alert, DomoAlert)
    assert alert.id == "42"
    assert alert.name == "Revenue Drop"


@pytest.mark.asyncio
async def test_get_by_id_return_raw(mock_auth, alert_dict):
    """get_by_id with return_raw=True returns ResponseGetData."""
    res = _make_res(is_success=True, response=alert_dict)

    with patch.object(alert_routes_core, "get_alert", return_value=res):
        raw = await DomoAlert.get_by_id(auth=mock_auth, alert_id=42, return_raw=True)

    assert isinstance(raw, ResponseGetData)
    assert raw.is_success


# ---------------------------------------------------------------------------
# DomoAlert.update_owner
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_owner_delegates_to_route(mock_auth, alert_dict):
    """update_owner must call the update_alert_owner route and update owner_id."""
    alert = DomoAlert.from_dict(auth=mock_auth, obj=alert_dict)
    res = _make_res(is_success=True, response=None)

    with patch.object(
        alert_routes_ownership, "update_alert_owner", return_value=res
    ) as mock_update:
        returned = await alert.update_owner(to_user_id=77)

        mock_update.assert_called_once()
        call_kwargs = mock_update.call_args.kwargs
        assert call_kwargs["alert_id"] == alert.id
        assert call_kwargs["to_user_id"] == 77

    assert alert.owner_id == "77"
    assert returned is alert  # fluent return


# ---------------------------------------------------------------------------
# DomoAlerts manager
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_domoalerts_get_returns_list(mock_auth):
    """DomoAlerts.get() must return a list of DomoAlert objects."""
    alerts_data = [
        {"id": 1, "name": "A1", "owner": 5},
        {"id": 2, "name": "A2", "owner": 5},
    ]
    res = _make_res(is_success=True, response=alerts_data)

    with patch.object(alert_routes_core, "list_alerts", return_value=res):
        manager = DomoAlerts(auth=mock_auth)
        result = await manager.get()

    assert isinstance(result, list)
    assert len(result) == 2
    assert all(isinstance(a, DomoAlert) for a in result)


@pytest.mark.asyncio
async def test_domoalerts_transfer_to_user(mock_auth):
    """DomoAlerts.transfer_to_user must delegate to the transfer_alerts route."""
    with patch.object(
        alert_routes_ownership, "transfer_alerts", return_value=[]
    ) as mock_transfer:
        manager = DomoAlerts(auth=mock_auth)
        await manager.transfer_to_user(from_user_id=5, to_user_id=99)

        mock_transfer.assert_called_once()
        call_kwargs = mock_transfer.call_args.kwargs
        assert call_kwargs["from_user_id"] == 5
        assert call_kwargs["to_user_id"] == 99
