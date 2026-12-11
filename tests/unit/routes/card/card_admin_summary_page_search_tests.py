"""Regression tests for a past bug.

`page_search_text` used to be silently ignored by
`search_cards_admin_summary`: `generate_body_search_cards_admin_summary`
built a `pageTitleSearchText` body key that Domo's
`POST /content/v2/cards/adminsummary` endpoint quietly drops (verified live
against `sandbox-instance` -- see the PR description for real before/after
counts), so every caller got the full unfiltered card set back with no
error and no warning.

The fix:
- `generate_body_search_cards_admin_summary(page_search_text=...)` now
  raises `CardSearch_UnsupportedFilterError` immediately instead of
  building a body the API ignores.
- `search_cards_admin_summary(page_search_text=...)` (and
  `DomoDatacenter.get_cards_admin_summary(page_search_text=...)`, which
  delegates to it) filter client-side against each card's
  `pageHierarchy` titles after fetching.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoDatacenter import DomoDatacenter
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import card as card_routes

CARD_ON_MATCHING_PAGE = {
    "id": 1,
    "title": "Card on Code of Conduct page",
    "pageHierarchy": [{"pageId": 100, "title": "Code of Conduct"}],
}

CARD_ON_OTHER_PAGE = {
    "id": 2,
    "title": "Card on Sales Overview page",
    "pageHierarchy": [{"pageId": 200, "title": "Sales Overview"}],
}

CARD_MATCHING_VIA_PARENT_PAGE = {
    "id": 3,
    "title": "Card in a sub-page of Code of Conduct",
    "pageHierarchy": [
        {
            "pageId": 300,
            "title": "Sub-page",
            "parentPageId": 100,
            "parentPageTitle": "Code of Conduct",
        }
    ],
}


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance",
        domo_access_token="test-token",
    )


def make_success_response(rows):
    res = MagicMock(spec=ResponseGetData)
    res.is_success = True
    res.response = list(rows)
    return res


@pytest.mark.unit
def test_generate_body_raises_on_page_search_text():
    """generate_body_search_cards_admin_summary must fail loudly, not build
    a body the API silently ignores."""
    with pytest.raises(card_routes.CardSearch_UnsupportedFilterError):
        card_routes.generate_body_search_cards_admin_summary(page_search_text="conduct")


@pytest.mark.unit
def test_generate_body_still_supports_card_search_text_and_page_ids():
    """Filters Domo's API actually enforces are untouched by the fix."""
    body = card_routes.generate_body_search_cards_admin_summary(
        card_search_text="conduct", page_ids=["100"]
    )
    assert body["cardTitleSearchText"] == "conduct"
    assert body["includeCardTitleClause"] is True
    assert body["pageIds"] == ["100"]
    assert "pageTitleSearchText" not in body


@pytest.mark.unit
@pytest.mark.asyncio
async def test_search_cards_admin_summary_filters_page_search_text_client_side(
    mock_auth,
):
    """search_cards_admin_summary(page_search_text=...) must return only the
    cards whose page hierarchy actually matches -- not the full unfiltered set.

    This is the regression test for a past bug: against the *old* code,
    `search_cards_admin_summary` had no `page_search_text` parameter at all,
    so this call raises TypeError there. Against the fix, it filters
    correctly.
    """
    with patch(
        "domolibrary.routes.card.gd.looper", new_callable=AsyncMock
    ) as mock_looper:
        mock_looper.return_value = make_success_response(
            [CARD_ON_MATCHING_PAGE, CARD_ON_OTHER_PAGE, CARD_MATCHING_VIA_PARENT_PAGE]
        )

        res = await card_routes.search_cards_admin_summary(
            auth=mock_auth,
            body=card_routes.generate_body_search_cards_admin_summary(),
            page_search_text="conduct",
            return_raw=True,
        )

    result_ids = {row["id"] for row in res.response}
    assert result_ids == {1, 3}, (
        f"expected only cards on/under a 'Code of Conduct' page, got {result_ids}"
    )

    # loop_until_end must be forced True: page_search_text is a client-side
    # filter, so `maximum` can't be used to cap the raw fetch (it would risk
    # truncating the unfiltered set before a real match later in the pages
    # is ever seen).
    assert mock_looper.call_args.kwargs["loop_until_end"] is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_search_cards_admin_summary_page_search_text_no_match(mock_auth):
    """A search term matching nothing must return zero rows, not the
    unfiltered set (the exact live symptom reported in a past bug)."""
    with patch(
        "domolibrary.routes.card.gd.looper", new_callable=AsyncMock
    ) as mock_looper:
        mock_looper.return_value = make_success_response(
            [CARD_ON_MATCHING_PAGE, CARD_ON_OTHER_PAGE]
        )

        res = await card_routes.search_cards_admin_summary(
            auth=mock_auth,
            body=card_routes.generate_body_search_cards_admin_summary(),
            page_search_text="zzzqqqnotarealthing",
            return_raw=True,
        )

    assert res.response == []


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_cards_admin_summary_filters_page_search_text_client_side(
    mock_auth,
):
    """DomoDatacenter.get_cards_admin_summary(page_search_text=...) must
    return only matching cards.

    This is the most faithful reproduction of the original bug: under the
    *old* code this call does not raise (both `get_cards_admin_summary` and
    `generate_body_search_cards_admin_summary` already accepted
    `page_search_text` before the fix) -- it silently returns every row the
    mocked API call produces, so the `len(...) == 1` assertion below fails
    for the same reason real callers got unfiltered results back.
    """
    with patch(
        "domolibrary.routes.card.gd.looper", new_callable=AsyncMock
    ) as mock_looper:
        mock_looper.return_value = make_success_response(
            [CARD_ON_MATCHING_PAGE, CARD_ON_OTHER_PAGE]
        )

        res = await DomoDatacenter(auth=mock_auth).get_cards_admin_summary(
            page_search_text="conduct",
            return_raw=True,
        )

    assert len(res.response) == 1
    assert res.response[0]["id"] == 1
