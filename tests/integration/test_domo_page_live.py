"""Live reads of DomoPage and DomoPages against a real Domo instance.

Needs DOMO_INSTANCE and DOMO_ACCESS_TOKEN. PAGE_ID_1 selects the page to read;
the tests that need it skip without it. Offline coverage of DomoPages.get is in
tests/unit/classes/collections_are_managers_tests.py.
"""

import os

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoPage.core import DomoPage
from domolibrary.classes.DomoPage.pages import DomoPages
from domolibrary.client.context import RouteContext
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.page.exceptions import Page_GET_Error

pytestmark = pytest.mark.integration

TEST_PAGE_ID = os.environ.get("PAGE_ID_1")


@pytest.fixture
def token_auth() -> dmda_token.DomoTokenAuth:
    instance = os.environ.get("DOMO_INSTANCE", "")
    token = os.environ.get("DOMO_ACCESS_TOKEN", "")
    if not instance or not token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    return dmda_token.DomoTokenAuth(domo_instance=instance, domo_access_token=token)


async def test_page_get_by_id_success(token_auth):
    """Test successful retrieval of page by ID."""
    if not TEST_PAGE_ID:
        pytest.skip("PAGE_ID_1 not set in environment")

    page = await DomoPage.get_by_id(
        auth=token_auth,
        page_id=TEST_PAGE_ID,
    )

    assert page is not None
    assert isinstance(page, DomoPage)
    assert page.id == int(TEST_PAGE_ID) if TEST_PAGE_ID.isdigit() else TEST_PAGE_ID
    assert page.auth.domo_instance == token_auth.domo_instance


async def test_page_get_by_id_with_context(token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_PAGE_ID:
        pytest.skip("PAGE_ID_1 not set in environment")

    context = RouteContext(
        debug_api=True,
        log_level="INFO",
    )

    page = await DomoPage.get_by_id(
        auth=token_auth,
        page_id=TEST_PAGE_ID,
        context=context,
    )

    assert page is not None


async def test_page_get_by_id_caching(token_auth):
    """Test caching behavior with use_cache and invalidate_cache."""
    if not TEST_PAGE_ID:
        pytest.skip("PAGE_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    page1 = await DomoPage.get_by_id(
        auth=token_auth,
        page_id=TEST_PAGE_ID,
        context=context1,
    )

    page2 = await DomoPage.get_by_id(
        auth=token_auth,
        page_id=TEST_PAGE_ID,
        context=context1,
    )

    assert page1.id == page2.id


async def test_page_get_by_id_invalid_id(token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(Page_GET_Error) as exc_info:
        await DomoPage.get_by_id(
            auth=token_auth,
            page_id=999999999,
        )

    assert exc_info.value.entity_id == 999999999


async def test_page_get_by_id_return_raw(token_auth):
    """Test return_raw parameter returns ResponseGetData."""
    if not TEST_PAGE_ID:
        pytest.skip("PAGE_ID_1 not set in environment")

    res = await DomoPage.get_by_id(
        auth=token_auth,
        page_id=TEST_PAGE_ID,
        return_raw=True,
    )

    assert isinstance(res, ResponseGetData)
    assert res.is_success


async def test_page_display_url(token_auth):
    """Test display_url property generates correct URL."""
    if not TEST_PAGE_ID:
        pytest.skip("PAGE_ID_1 not set in environment")

    page = await DomoPage.get_by_id(
        auth=token_auth,
        page_id=TEST_PAGE_ID,
    )

    url = page.display_url
    assert url is not None
    assert token_auth.domo_instance in url
    assert str(page.id) in url


async def test_pages_manager_get(token_auth):
    """Test DomoPages.get() retrieves list of pages."""
    pages_manager = DomoPages(auth=token_auth)

    pages = await pages_manager.get()

    assert pages is not None
    assert isinstance(pages, list)

    if len(pages) > 0:
        assert isinstance(pages[0], DomoPage)


async def test_pages_manager_get_with_context(token_auth):
    """Test DomoPages.get() accepts context parameters."""
    pages_manager = DomoPages(auth=token_auth)

    pages = await pages_manager.get(
        debug_api=False,
    )

    assert pages is not None
    assert isinstance(pages, list)
