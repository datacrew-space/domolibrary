"""Unit tests for the read-only status/history publish routes (mocked HTTP)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.publish import publications as routes

CASES = [
    ("get_publication_status", [], "publication/status"),
    ("get_publications_status", [], "publications/status"),
    ("get_all_publications_status", [], "publications/status/all"),
    ("get_publication_status_by_id", ["abc-123"], "publications/status/abc-123"),
    ("get_publication_summary_counts", [], "publications/summaries/counts"),
    ("get_publication_history", ["abc-123"], "publications/abc-123/history"),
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
        "domolibrary.routes.publish.publications.gd.get_data", new_callable=AsyncMock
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
        "domolibrary.routes.publish.publications.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = _res(False)
        with pytest.raises(routes.GET_PublishStatus_Error):
            await getattr(routes, fn)(mock_auth, *args)


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn", "args", "suffix"), CASES)
async def test_route_return_raw_skips_raise(mock_auth, fn, args, suffix):
    """return_raw=True hands back a failed response instead of raising."""
    failed = _res(False)
    with patch(
        "domolibrary.routes.publish.publications.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = failed
        res = await getattr(routes, fn)(mock_auth, *args, return_raw=True)
    assert res is failed
