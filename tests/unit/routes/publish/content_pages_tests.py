"""Unit tests for the read-only publish content/page GET routes.

Mocked HTTP only (no network). Covers the URL and method of each route in
``domolibrary.routes.publish.content`` plus the non-2xx / return_raw
behaviour shared by all of them.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import publish as publish_routes
from domolibrary.routes.publish import content as pcp
from domolibrary.routes.publish import exceptions as publish_routes_exceptions

CASES = [
    ("get_page_associations", {}, "/api/publish/v2/associations/pages"),
    (
        "get_email_configs",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/email-configs",
    ),
    (
        "get_embed_content",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/embed-content",
    ),
    (
        "get_file_details",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/file/details",
    ),
    (
        "get_file",
        {"publication_id": "pub-1", "data_file_id": "file-9"},
        "/api/publish/v2/publications/contents/pub-1/file/file-9",
    ),
    (
        "get_filter_view",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/filter-view",
    ),
    (
        "get_form_definition",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/form",
    ),
    (
        "get_org_templates",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/org-templates",
    ),
    (
        "get_publication_page",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/page",
    ),
    (
        "get_page_embed",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/page-embed",
    ),
    (
        "get_page_navigations",
        {"publication_id": "pub-1"},
        "/api/publish/v2/publications/contents/pub-1/pages/navigations",
    ),
    (
        "get_variable_definition",
        {"publication_id": "pub-1", "content_type": "CARD", "content_id": "c-7"},
        "/api/publish/v2/publications/contents/pub-1/variables/CARD/c-7",
    ),
]


@pytest.fixture
def mock_auth() -> dmda_token.DomoTokenAuth:
    """Return a token auth object that never touches the network."""
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )


def _response(success: bool) -> MagicMock:
    """Build a mocked ResponseGetData with the given success flag."""
    res = MagicMock(spec=ResponseGetData)
    res.is_success = success
    res.response = {} if success else {"error": "boom"}
    res.status = 200 if success else 500
    return res


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn_name", "kwargs", "expected_path"), CASES)
async def test_route_gets_expected_url(mock_auth, fn_name, kwargs, expected_path):
    """Each route issues a GET to its documented path."""
    with patch(
        "domolibrary.routes.publish.content.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = _response(True)
        res = await getattr(pcp, fn_name)(auth=mock_auth, **kwargs)

    assert res.is_success
    call = m.call_args.kwargs
    assert call["method"] == "GET"
    assert call["url"] == f"https://test-instance.domo.com{expected_path}"


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.parametrize(("fn_name", "kwargs", "expected_path"), CASES)
async def test_route_raises_on_non_2xx(mock_auth, fn_name, kwargs, expected_path):
    """A failed response raises GET_Publish_Error."""
    with patch(
        "domolibrary.routes.publish.content.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = _response(False)
        with pytest.raises(publish_routes_exceptions.GET_Publish_Error):
            await getattr(pcp, fn_name)(auth=mock_auth, **kwargs)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_return_raw_skips_error(mock_auth):
    """return_raw=True returns the failed response instead of raising."""
    with patch(
        "domolibrary.routes.publish.content.gd.get_data", new_callable=AsyncMock
    ) as m:
        m.return_value = _response(False)
        res = await pcp.get_form_definition(
            auth=mock_auth, publication_id="pub-1", return_raw=True
        )

    assert not res.is_success
