"""Unit tests for BeastMode CRUD routes and manager wiring.

Tests:
- create_beastmode: POST to /api/query/v1/functions/template
- update_beastmode: PUT to /api/query/v1/functions/template/{id}
- delete_beastmode: DELETE to /api/query/v1/functions/template/{id}
- DomoBeastModes.get_by_page: returns list[DomoBeastMode]
- DomoCard_BeastModesManager.get: delegates to DomoBeastModes.get_by_card
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import beastmode as beastmode_routes


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance",
        domo_access_token="test-token",
    )


def make_success_response(response_data=None):
    res = MagicMock(spec=ResponseGetData)
    res.is_success = True
    res.response = response_data or {}
    return res


def make_failure_response():
    res = MagicMock(spec=ResponseGetData)
    res.is_success = False
    res.response = {}
    res.status = 500
    return res


# ---------------------------------------------------------------------------
# create_beastmode
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_beastmode_posts_to_correct_url(mock_auth):
    """create_beastmode should POST to /api/query/v1/functions/template."""
    success_res = make_success_response({"id": "999", "name": "My BM"})

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        res = await beastmode_routes.create_beastmode(
            auth=mock_auth,
            name="My BM",
            expression="SUM(`Sales`)",
            dataset_id="ds-123",
        )

    assert res.is_success
    call_kwargs = mock_get_data.call_args
    assert call_kwargs.kwargs["method"] == "POST"
    assert call_kwargs.kwargs["url"].endswith("/api/query/v1/functions/template")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_beastmode_sends_correct_body(mock_auth):
    """create_beastmode body must include name, expression, and dataset link."""
    success_res = make_success_response({"id": "999"})

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        await beastmode_routes.create_beastmode(
            auth=mock_auth,
            name="Revenue BM",
            expression="SUM(`Revenue`)",
            dataset_id="ds-456",
            data_type="LONG",
            aggregated=True,
        )

    body = mock_get_data.call_args.kwargs["body"]
    assert body["name"] == "Revenue BM"
    assert body["expression"] == "SUM(`Revenue`)"
    assert body["links"][0]["resource"]["id"] == "ds-456"
    assert body["dataType"] == "LONG"
    assert body["aggregated"] is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_beastmode_default_params(mock_auth):
    """create_beastmode defaults: data_type=STRING, aggregated=False."""
    success_res = make_success_response({"id": "1"})

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        await beastmode_routes.create_beastmode(
            auth=mock_auth,
            name="Test",
            expression="`col`",
            dataset_id="ds-1",
        )

    body = mock_get_data.call_args.kwargs["body"]
    assert body["dataType"] == "STRING"
    assert body["aggregated"] is False


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_beastmode_raises_on_failure(mock_auth):
    """create_beastmode raises BeastMode_CRUD_Error when API call fails."""
    from domolibrary.routes.beastmode import BeastMode_CRUD_Error

    failure_res = make_failure_response()

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = failure_res

        with pytest.raises(BeastMode_CRUD_Error):
            await beastmode_routes.create_beastmode(
                auth=mock_auth,
                name="Bad BM",
                expression="`x`",
                dataset_id="ds-bad",
            )


# ---------------------------------------------------------------------------
# update_beastmode
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_beastmode_puts_to_correct_url(mock_auth):
    """update_beastmode should PUT to .../functions/template/{id}."""
    success_res = make_success_response({"id": "42"})

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        res = await beastmode_routes.update_beastmode(
            auth=mock_auth,
            beastmode_id="42",
            name="Updated Name",
        )

    assert res.is_success
    call_kwargs = mock_get_data.call_args.kwargs
    assert call_kwargs["method"] == "PUT"
    assert call_kwargs["url"].endswith("/api/query/v1/functions/template/42")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_beastmode_only_sends_non_none_fields(mock_auth):
    """update_beastmode body must only include keys that are not None."""
    success_res = make_success_response({"id": "7"})

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        await beastmode_routes.update_beastmode(
            auth=mock_auth,
            beastmode_id="7",
            name="New Name",
            expression=None,
        )

    body = mock_get_data.call_args.kwargs["body"]
    assert "name" in body
    assert "expression" not in body


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_beastmode_raises_on_failure(mock_auth):
    """update_beastmode raises BeastMode_CRUD_Error when API call fails."""
    from domolibrary.routes.beastmode import BeastMode_CRUD_Error

    failure_res = make_failure_response()

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = failure_res

        with pytest.raises(BeastMode_CRUD_Error):
            await beastmode_routes.update_beastmode(
                auth=mock_auth,
                beastmode_id="999",
                name="x",
            )


# ---------------------------------------------------------------------------
# delete_beastmode
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_delete_beastmode_deletes_correct_url(mock_auth):
    """delete_beastmode should DELETE .../functions/template/{id}."""
    success_res = make_success_response()

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = success_res

        res = await beastmode_routes.delete_beastmode(
            auth=mock_auth,
            beastmode_id="55",
        )

    assert res.is_success
    call_kwargs = mock_get_data.call_args.kwargs
    assert call_kwargs["method"] == "DELETE"
    assert call_kwargs["url"].endswith("/api/query/v1/functions/template/55")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_delete_beastmode_raises_on_failure(mock_auth):
    """delete_beastmode raises BeastMode_CRUD_Error when API call fails."""
    from domolibrary.routes.beastmode import BeastMode_CRUD_Error

    failure_res = make_failure_response()

    with patch(
        "domolibrary.routes.beastmode.gd.get_data", new_callable=AsyncMock
    ) as mock_get_data:
        mock_get_data.return_value = failure_res

        with pytest.raises(BeastMode_CRUD_Error):
            await beastmode_routes.delete_beastmode(
                auth=mock_auth,
                beastmode_id="55",
            )


# ---------------------------------------------------------------------------
# DomoBeastModes.get_by_page
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_by_page_returns_list_of_domo_beast_modes(mock_auth):
    """DomoBeastModes.get_by_page should return list[DomoBeastMode]."""
    from domolibrary.classes.DomoBeastMode.core import DomoBeastMode
    from domolibrary.classes.DomoBeastMode.manager import DomoBeastModes

    fake_bm_dicts = [
        {"id": "1", "name": "BM1", "locked": False, "legacyId": "calc_1", "links": []},
        {"id": "2", "name": "BM2", "locked": True, "legacyId": "calc_2", "links": []},
    ]

    with patch(
        "domolibrary.classes.DomoBeastMode.manager.beastmode_routes.get_page_beastmodes",
        new_callable=AsyncMock,
    ) as mock_route:
        mock_route.return_value = fake_bm_dicts

        manager = DomoBeastModes(auth=mock_auth)
        result = await manager.get_by_page(page_id="page-123")

    assert isinstance(result, list)
    assert len(result) == 2
    assert all(isinstance(bm, DomoBeastMode) for bm in result)
    assert result[0].id == "1"
    assert result[1].id == "2"
    mock_route.assert_called_once()
    call_kwargs = mock_route.call_args.kwargs
    assert call_kwargs["page_id"] == "page-123"


# ---------------------------------------------------------------------------
# DomoCard_BeastModesManager.get
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_card_beast_modes_manager_get_delegates_to_beastmodes(mock_auth):
    """DomoCard_BeastModesManager.get should call DomoBeastModes.get_by_card."""
    from domolibrary.classes.DomoBeastMode.core import DomoBeastMode
    from domolibrary.classes.DomoCard.manager_beastmodes import (
        DomoCard_BeastModesManager,
    )

    fake_bm = DomoBeastMode(
        id="10",
        auth=mock_auth,
        name="Card BM",
        locked=False,
        legacy_id="calc_10",
        raw={},
    )

    # Build a minimal parent card mock
    parent = MagicMock()
    parent.auth = mock_auth
    parent.id = "card-999"

    manager = DomoCard_BeastModesManager(parent=parent)

    with patch(
        "domolibrary.classes.DomoBeastMode.manager.DomoBeastModes.get_by_card",
        new_callable=AsyncMock,
        return_value=[fake_bm],
    ):
        result = await manager.get()

    assert len(result) == 1
    assert result[0].id == "10"
    assert manager.beast_modes == result


# ---------------------------------------------------------------------------
# update_beastmode — empty body guard
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_update_beastmode_empty_body_raises(mock_auth):
    """update_beastmode with neither name nor expression must raise BeastMode_CRUD_Error."""
    from domolibrary.routes.beastmode import BeastMode_CRUD_Error

    with pytest.raises(BeastMode_CRUD_Error):
        await beastmode_routes.update_beastmode(
            auth=mock_auth,
            beastmode_id="99",
            name=None,
            expression=None,
        )


# ---------------------------------------------------------------------------
# get_page_beastmodes — deduplication
# ---------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_page_beastmodes_deduplication(mock_auth):
    """get_page_beastmodes must return each beast mode ID exactly once.

    Calls the decorated function with mocked dependencies. The function
    returns a list (not ResponseGetData), so we mock the route_function
    wrapper's internals by patching the underlying dependencies.
    """
    duplicate_bm = {
        "id": "10",
        "name": "Dupe BM",
        "locked": False,
        "legacyId": "c",
        "links": [],
        "status": "ACTIVE",
    }
    fake_page = {"cards": [{"id": "c-1"}, {"id": "c-2"}]}

    with (
        patch(
            "domolibrary.routes.page.core.get_page_definition",
            new_callable=AsyncMock,
        ) as mock_page,
        patch(
            "domolibrary.routes.beastmode.get_card_beastmodes",
            new_callable=AsyncMock,
        ) as mock_card_bms,
    ):
        mock_page.return_value = MagicMock(is_success=True, response=fake_page)
        mock_card_bms.return_value = [duplicate_bm]

        result = await beastmode_routes.get_page_beastmodes(
            page_id="page-1", auth=mock_auth, context=None
        )

    assert len(result) == 1, f"Expected 1 deduplicated BM, got {len(result)}"
    assert result[0]["id"] == "10"
