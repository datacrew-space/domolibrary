"""Route-level tests for the publish routes that shipped before the package move (#1577)."""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.publish import content as publish_routes_content
from domolibrary.routes.publish import exceptions as publish_routes_exceptions
from domolibrary.routes.publish import publications as publish_routes_publications
from domolibrary.routes.publish import subscriptions as publish_routes_subscriptions

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)
BASE = "https://test-instance.domo.com/api/publish/v2"


def _fake(captured: dict, *, response=None, is_success=True, status=200):
    async def fake(**kwargs):
        captured.update(kwargs)
        return ResponseGetData(
            status=status,
            response=response if response is not None else {},
            is_success=is_success,
        )

    return fake


def _route(name):
    """Find the route function in the one publish route module that defines it."""
    for module in (
        publish_routes_content,
        publish_routes_publications,
        publish_routes_subscriptions,
    ):
        if hasattr(module, name):
            return getattr(module, name)
    raise AttributeError(name)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_subscriber_content_details_uses_upper_case_get(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured))

    await publish_routes_content.get_subscriber_content_details(
        token_auth, "pub-1", "subscriber"
    )

    assert captured["method"] == "GET"
    assert (
        captured["url"] == f"{BASE}/associations/pub-1/subscribers/subscriber.domo.com"
    )


@pytest.mark.unit
@pytest.mark.asyncio
async def test_add_subscriber_domain_failure_raises_crud_error(monkeypatch):
    captured: dict = {}
    monkeypatch.setattr(
        gd,
        "get_data",
        _fake(captured, response="boom", is_success=False, status=500),
    )

    with pytest.raises(publish_routes_exceptions.CRUD_Publish_Error):
        await publish_routes_subscriptions.add_subscriber_domain(
            token_auth, "subscriber"
        )

    assert captured["method"] == "PUT"


READ_CASES = [
    ("get_publication_by_id", ["pub-1"], "publication/pub-1"),
    (
        "get_publish_subscriptions",
        ["pub-1"],
        "publications/summaries/pub-1/subscriptions",
    ),
    ("get_subscription_by_id", ["sub-1"], "subscription/sub-1"),
    ("get_subscription_summaries", [], "subscription/summaries"),
    ("get_subscription_invitations", [], "subscription/invites"),
    ("get_subscriber_domains", [], "proxy_user?parts=SUBSCRIPTION_COUNT"),
    (
        "get_subscriber_content_details",
        ["pub-1", "subscriber"],
        "associations/pub-1/subscribers/subscriber.domo.com",
    ),
]

WRITE_CASES = [
    ("create_publish_job", [{"name": "n"}], "POST", "publication", {"name": "n"}),
    (
        "update_publish_job",
        ["pub-1", {"name": "n"}],
        "PUT",
        "publication/pub-1",
        {"name": "n"},
    ),
    (
        "refresh_publish_jobs",
        [["pub-1", "pub-2"]],
        "PUT",
        "publication/refresh",
        {"publicationIds": ["pub-1", "pub-2"]},
    ),
    ("accept_invite_by_id", ["sub-1"], "POST", "subscription/sub-1", None),
    (
        "accept_invite_by_id_v2",
        ["pub-1", "owner-1"],
        "POST",
        "subscriptions/v2",
        {
            "publicationId": "pub-1",
            "customerId": "",
            "domain": "",
            "groupIds": [],
            "userId": "owner-1",
            "userIds": [],
        },
    ),
    (
        "add_subscriber_domain",
        ["subscriber"],
        "PUT",
        "proxy_user/domain/subscriber.domo.com/",
        {"tenantId": "subscriber.domo.com"},
    ),
]

RETURN_RAW_READS = [c for c in READ_CASES if c[0] != "get_subscriber_content_details"]


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), READ_CASES)
async def test_read_route_issues_get_to_expected_url(monkeypatch, fn, args, suffix):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured, response={"ok": True}))

    res = await _route(fn)(token_auth, *args)

    assert res.is_success
    assert captured["method"] == "GET"
    assert captured["url"] == f"{BASE}/{suffix}"


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), READ_CASES)
async def test_read_route_raises_get_publish_error(monkeypatch, fn, args, suffix):
    captured: dict = {}
    monkeypatch.setattr(
        gd, "get_data", _fake(captured, response="nope", is_success=False, status=404)
    )

    with pytest.raises(publish_routes_exceptions.GET_Publish_Error):
        await _route(fn)(token_auth, *args)


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), RETURN_RAW_READS)
async def test_read_route_return_raw_skips_error(monkeypatch, fn, args, suffix):
    captured: dict = {}
    monkeypatch.setattr(
        gd, "get_data", _fake(captured, response="nope", is_success=False, status=500)
    )

    res = await _route(fn)(token_auth, *args, return_raw=True)

    assert not res.is_success
    assert res.status == 500


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "method", "suffix", "body"), WRITE_CASES)
async def test_write_route_sends_expected_request(
    monkeypatch, fn, args, method, suffix, body
):
    captured: dict = {}
    monkeypatch.setattr(gd, "get_data", _fake(captured))

    res = await _route(fn)(token_auth, *args)

    assert res.is_success
    assert captured["method"] == method
    assert captured["url"] == f"{BASE}/{suffix}"
    assert captured.get("body") == body


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "method", "suffix", "body"), WRITE_CASES)
async def test_write_route_raises_crud_publish_error(
    monkeypatch, fn, args, method, suffix, body
):
    captured: dict = {}
    monkeypatch.setattr(
        gd, "get_data", _fake(captured, response="nope", is_success=False, status=500)
    )

    with pytest.raises(publish_routes_exceptions.CRUD_Publish_Error):
        await _route(fn)(token_auth, *args)


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize("fn", ["create_publish_job", "update_publish_job"])
async def test_job_writes_return_raw_skips_error(monkeypatch, fn):
    captured: dict = {}
    monkeypatch.setattr(
        gd, "get_data", _fake(captured, response="nope", is_success=False, status=500)
    )
    args = [{"name": "n"}] if fn == "create_publish_job" else ["pub-1", {"name": "n"}]

    res = await _route(fn)(token_auth, *args, return_raw=True)

    assert not res.is_success


@pytest.mark.unit
@pytest.mark.asyncio
async def test_search_publications_pages_through_looper(monkeypatch):
    captured: dict = {}

    async def fake_looper(**kwargs):
        captured.update(kwargs)
        return ResponseGetData(status=200, response=[{"id": "1"}], is_success=True)

    monkeypatch.setattr(gd, "looper", fake_looper)

    res = await publish_routes_publications.search_publications(
        token_auth, search_term="sales", limit=25, offset=5
    )

    assert res.response == [{"id": "1"}]
    assert captured["method"] == "GET"
    assert captured["url"] == f"{BASE}/publication/summaries"
    assert captured["fixed_params"] == {"searchTerm": "sales"}
    assert captured["limit"] == 25
    assert captured["skip"] == 5


@pytest.mark.unit
@pytest.mark.asyncio
async def test_search_publications_failure_raises_get_publish_error(monkeypatch):
    async def fake_looper(**kwargs):
        return ResponseGetData(status=500, response="nope", is_success=False)

    monkeypatch.setattr(gd, "looper", fake_looper)

    with pytest.raises(publish_routes_exceptions.GET_Publish_Error):
        await publish_routes_publications.search_publications(token_auth)


@pytest.mark.unit
def test_generate_publish_body_builds_publish_payload():
    body = publish_routes_publications.generate_publish_body(
        url="pub.domo.com",
        sub_domain_ls=["a.domo.com"],
        content_ls=["card-1"],
        name="name",
        description="desc",
        unique_id="id-1",
        is_new=True,
    )

    assert body == {
        "id": "id-1",
        "name": "name",
        "description": "desc",
        "domain": "pub.domo.com",
        "content": ["card-1"],
        "subscriberDomain": ["a.domo.com"],
        "new": "true",
    }


@pytest.mark.unit
def test_generate_publish_body_defaults_empty_lists():
    body = publish_routes_publications.generate_publish_body(
        url="pub.domo.com",
        sub_domain_ls=None,
        content_ls=None,
        name="name",
        description="desc",
        unique_id="id-1",
        is_new=False,
    )

    assert body["content"] == []
    assert body["subscriberDomain"] == []
    assert body["new"] == "false"
