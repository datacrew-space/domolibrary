"""Unit tests for the class methods wrapping the publish subscription GET routes.

Every route in ``routes/publish/subscriptions.py`` has a matching method on
``DomoEverywhere`` (instance-wide reads) or ``DomoSubscription`` (one
subscription). The route is patched, so no network is touched.
"""

from __future__ import annotations

from typing import Any

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoEverywhere.core import DomoEverywhere, DomoSubscription
from domolibrary.client.context import RouteContext
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import publish as subscription_routes
from domolibrary.routes.publish import exceptions as subscription_routes_exceptions
from domolibrary.routes.publish import (
    subscriptions as subscription_routes_subscriptions,
)

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)

# (class method name, route function name, call kwargs, expected route kwargs)
EVERYWHERE_CASES: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = [
    (
        "get_subscription_invite_counts",
        "get_subscription_invite_counts",
        {},
        {},
    ),
    (
        "get_subscription_summary_counts",
        "get_subscription_summary_counts",
        {},
        {},
    ),
    ("list_all_subscriptions", "list_all_subscriptions", {}, {}),
    (
        "list_subscription_invites",
        "list_subscription_invites",
        {"limit": 40, "offset": 80},
        {"limit": 40, "offset": 80},
    ),
    ("count_subscription_invites", "count_subscription_invites", {}, {}),
    (
        "list_public_subscription_invites",
        "list_public_subscription_invites",
        {},
        {},
    ),
    (
        "get_subscription_status",
        "get_subscription_status",
        {"package_publication_id": "pkg-1"},
        {"package_publication_id": "pkg-1"},
    ),
    (
        "list_subscription_summaries",
        "list_subscription_summaries",
        {"limit": 10, "offset": 20},
        {"limit": 10, "offset": 20},
    ),
    ("count_subscription_summaries", "count_subscription_summaries", {}, {}),
    (
        "get_subscription_summaries_by_pub_id",
        "get_subscription_summaries_by_pub_id",
        {"pub_id": "pub-1"},
        {"pub_id": "pub-1"},
    ),
]

# (class method name, route function name)
SUBSCRIPTION_CASES: list[tuple[str, str]] = [
    ("get_with_share", "get_subscription_with_share"),
    ("get_share", "get_subscription_share"),
    ("get_share_groups", "get_subscription_share_groups"),
]


def _ok() -> ResponseGetData:
    return ResponseGetData(status=200, response={"ok": True}, is_success=True)


def _capture(monkeypatch: pytest.MonkeyPatch, route_name: str) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    res = _ok()

    async def fake(**kwargs: Any) -> ResponseGetData:
        calls.append(kwargs)
        return res

    monkeypatch.setattr(subscription_routes_subscriptions, route_name, fake)
    calls.append({"_res": res})
    return calls


def _subscription() -> DomoSubscription:
    return DomoSubscription.from_dict(
        auth=token_auth,
        obj={
            "id": "sub-1",
            "publicationId": "pub-1",
            "domain": "sub.domo.com",
            "publisherDomain": "pub.domo.com",
        },
    )


@pytest.mark.parametrize(
    ("method", "route", "kwargs", "expected"),
    EVERYWHERE_CASES,
    ids=[case[0] for case in EVERYWHERE_CASES],
)
async def test_everywhere_method_calls_route(
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    route: str,
    kwargs: dict[str, Any],
    expected: dict[str, Any],
) -> None:
    calls = _capture(monkeypatch, route)
    res = calls.pop(0)["_res"]

    result = await getattr(DomoEverywhere(auth=token_auth), method)(**kwargs)

    assert result is res
    assert len(calls) == 1
    call = calls[0]
    assert call.pop("auth") is token_auth
    assert isinstance(call.pop("context"), RouteContext)
    assert call == expected


@pytest.mark.parametrize(
    ("method", "route"),
    SUBSCRIPTION_CASES,
    ids=[case[0] for case in SUBSCRIPTION_CASES],
)
async def test_subscription_method_calls_route(
    monkeypatch: pytest.MonkeyPatch, method: str, route: str
) -> None:
    calls = _capture(monkeypatch, route)
    res = calls.pop(0)["_res"]

    result = await getattr(_subscription(), method)()

    assert result is res
    assert len(calls) == 1
    call = calls[0]
    assert call.pop("auth") is token_auth
    assert isinstance(call.pop("context"), RouteContext)
    assert call == {"subscription_id": "sub-1"}


async def test_everywhere_method_forwards_caller_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _capture(monkeypatch, "list_all_subscriptions")
    calls.pop(0)
    context = RouteContext(debug_api=True)

    await DomoEverywhere(auth=token_auth).list_all_subscriptions(context=context)

    assert calls[0]["context"].debug_api is True


async def test_subscription_method_forwards_debug_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _capture(monkeypatch, "get_subscription_share")
    calls.pop(0)

    await _subscription().get_share(debug_api=True)

    assert calls[0]["context"].debug_api is True


async def test_route_error_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(**kwargs: Any) -> ResponseGetData:
        res = ResponseGetData(status=404, response="nope", is_success=False)
        raise subscription_routes_exceptions.GET_PublishSubscriptions_Error(res)

    monkeypatch.setattr(
        subscription_routes_subscriptions, "get_subscription_status", boom
    )

    with pytest.raises(subscription_routes_exceptions.GET_PublishSubscriptions_Error):
        await DomoEverywhere(auth=token_auth).get_subscription_status(
            package_publication_id="pkg-1"
        )
