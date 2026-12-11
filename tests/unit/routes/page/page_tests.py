r"""
Test file for page routes.
Tests page retrieval and definition functionality.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.routes import page as page_routes

load_dotenv()

# Setup authentication for tests
token_auth = dmda.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token validation."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    result = await token_auth.print_is_token()
    assert result is True


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test getting page by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    page_id = os.environ.get("PAGE_ID_1")
    if not page_id:
        pytest.skip("PAGE_ID_1 not set in environment")

    res = await page_routes.get_page_by_id(auth=token_auth, page_id=page_id)

    assert res.is_success
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test getting page definition."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    page_id = os.environ.get("PAGE_ID_1")
    if not page_id:
        pytest.skip("PAGE_ID_1 not set in environment")

    res = await page_routes.get_page_definition(auth=token_auth, page_id=page_id)

    assert res.is_success
    assert res.response is not None
    assert isinstance(res.response, dict)
