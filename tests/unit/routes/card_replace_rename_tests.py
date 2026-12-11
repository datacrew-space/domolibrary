"""The card owner/page routes REPLACE; their names now say so.

`update_card_owners` / `update_card_pages` PUT the whole list — "update" read as
"add" and it is not. They are renamed to `replace_*`, with the old names kept as
deprecated aliases because this is a published library.

These tests pin that the aliases forward IDENTICALLY, which is the actual risk
of a rename.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import card as card_routes

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)
_OWNERS = [{"id": "1", "type": "USER"}, {"id": "2", "type": "GROUP"}]


def _fake(calls):
    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(status=200, response={}, is_success=True)

    return fake


@pytest.mark.asyncio
async def test_replace_card_owners_puts_the_whole_list(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    await card_routes.replace_card_owners(auth=token_auth, card_id="c1", owners=_OWNERS)

    assert calls[0]["method"] == "PUT", "a delta verb would not be a replace"
    assert calls[0]["url"].endswith("/content/v1/cards/c1/owners")
    assert calls[0]["body"] == _OWNERS


@pytest.mark.asyncio
async def test_replace_card_pages_puts_the_whole_list(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    await card_routes.replace_card_pages(
        auth=token_auth, card_id="c1", page_ids=[7, "8"]
    )

    assert calls[0]["method"] == "PUT"
    assert calls[0]["url"].endswith("/content/v1/cards/c1/pages")
    assert calls[0]["body"] == [7, 8]


@pytest.mark.asyncio
async def test_update_card_owners_alias_forwards_identically(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    with pytest.deprecated_call():
        await card_routes.update_card_owners(
            auth=token_auth, card_id="c1", owners=_OWNERS
        )

    assert calls[0]["method"] == "PUT"
    assert calls[0]["url"].endswith("/content/v1/cards/c1/owners")
    assert calls[0]["body"] == _OWNERS


@pytest.mark.asyncio
async def test_update_card_pages_alias_forwards_identically(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    with pytest.deprecated_call():
        await card_routes.update_card_pages(
            auth=token_auth, card_id="c1", page_ids=[7, "8"]
        )

    assert calls[0]["method"] == "PUT"
    assert calls[0]["body"] == [7, 8]


@pytest.mark.asyncio
async def test_empty_lists_are_still_refused(monkeypatch):
    """An empty list against a REPLACE endpoint would strip every owner/page."""
    monkeypatch.setattr(gd, "get_data", _fake([]))

    with pytest.raises(ValueError):
        await card_routes.replace_card_owners(auth=token_auth, card_id="c1", owners=[])
    with pytest.raises(ValueError):
        await card_routes.replace_card_pages(auth=token_auth, card_id="c1", page_ids=[])
