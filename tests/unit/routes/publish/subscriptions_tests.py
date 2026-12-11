"""Unit tests for the read-only subscription publish routes (mocked HTTP)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.publish import subscriptions as routes

CASES = [
    ("get_subscription_invite_counts", [], "subscription/invites/counts"),
    ("get_subscription_summary_counts", [], "subscription/summaries/counts"),
    ("get_subscription_with_share", ["abc-123"], "subscription/abc-123/share"),
    ("list_all_subscriptions", [], "subscriptions/all"),
    ("list_subscription_invites", [], "subscriptions/invites"),
    ("count_subscription_invites", [], "subscriptions/invites/counts"),
    ("list_public_subscription_invites", [], "subscriptions/invites/public"),
    (
        "get_subscription_share_groups",
        ["abc-123"],
        "subscriptions/share/groups/abc-123",
    ),
    ("get_subscription_status", ["abc-123"], "subscriptions/status/abc-123"),
    ("list_subscription_summaries", [], "subscriptions/summaries"),
    ("count_subscription_summaries", [], "subscriptions/summaries/counts"),
    (
        "get_subscription_summaries_by_pub_id",
        ["abc-123"],
        "subscriptions/summaries/abc-123",
    ),
    ("get_subscription_share", ["abc-123"], "subscriptions/abc-123/share"),
]


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )


def _res(ok: bool):
    res = MagicMock(spec=ResponseGetData)
    res.is_success = ok
    res.response = {} if ok else {"message": "boom"}
    res.status = 200 if ok else 500
    return res


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), CASES)
async def test_route_gets_correct_url(mock_auth, fn, args, suffix):
    """Each route issues GET to /api/publish/v2/<suffix>."""
    with patch(
        "domolibrary.routes.publish.subscriptions.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = _res(True)
        res = await getattr(routes, fn)(mock_auth, *args)
    assert res.is_success
    kw = m.call_args.kwargs
    assert kw["method"] == "GET"
    assert kw["url"] == f"https://test-instance.domo.com/api/publish/v2/{suffix}"


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), CASES)
async def test_route_raises_on_failure(mock_auth, fn, args, suffix):
    """Each route raises its named error on a non-2xx response."""
    with patch(
        "domolibrary.routes.publish.subscriptions.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = _res(False)
        with pytest.raises(routes.GET_PublishSubscriptions_Error):
            await getattr(routes, fn)(mock_auth, *args)


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), CASES)
async def test_route_return_raw_skips_raise(mock_auth, fn, args, suffix):
    """return_raw=True hands back a failed response instead of raising."""
    failed = _res(False)
    with patch(
        "domolibrary.routes.publish.subscriptions.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = failed
        res = await getattr(routes, fn)(mock_auth, *args, return_raw=True)
    assert res is failed


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fn", ["list_subscription_invites", "list_subscription_summaries"]
)
async def test_paged_routes_pass_limit_offset(mock_auth, fn):
    """limit/offset are sent as query params and omitted when unset."""
    with patch(
        "domolibrary.routes.publish.subscriptions.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = _res(True)
        await getattr(routes, fn)(mock_auth, limit=40, offset=0)
        assert m.call_args.kwargs["params"] == {"limit": 40, "offset": 0}
        await getattr(routes, fn)(mock_auth)
        assert m.call_args.kwargs["params"] is None
