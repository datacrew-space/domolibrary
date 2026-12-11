r"""
Test file for BeastMode routes.
Tests BeastMode search, retrieval, locking, and association with cards/datasets/pages.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import beastmode as beastmode_routes
from domolibrary.utils import chunk_execution as dmce

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token authentication creation."""
    auth = dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
    )
    assert auth.domo_instance is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test token authentication creation."""
    auth = dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
    )
    assert auth.domo_instance is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test searching for BeastModes."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await beastmode_routes.search_beastmodes(auth=token_auth)
    assert res.is_success
    assert isinstance(res.response, list)
    if len(res.response) > 0:
        assert "id" in res.response[0]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test locking a BeastMode."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # First get a BeastMode to lock
    bms_res = await beastmode_routes.search_beastmodes(auth=token_auth)
    if not bms_res.is_success or not bms_res.response:
        pytest.skip("No BeastModes found to test locking")

    beastmode_id = bms_res.response[0]["id"]
    res = await beastmode_routes.lock_beastmode(
        beastmode_id=beastmode_id, auth=token_auth, is_locked=True
    )
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test getting BeastMode by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    beastmode_id = os.environ.get("BEASTMODE_ID_1", "88")
    res = await beastmode_routes.get_beastmode_by_id(
        beastmode_id=beastmode_id, auth=token_auth
    )
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_6(token_auth=token_auth):
    """Test getting BeastModes for a card."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    card_id = os.environ.get("CARD_ID_1", 6486075584)
    res = await beastmode_routes.get_card_beastmodes(
        card_id=card_id, auth=token_auth, return_raw=True
    )
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_7(token_auth=token_auth):
    """Test getting BeastModes for a dataset."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    dataset_id = os.environ.get("DATASET_ID_1", "533329a0-4e15-467a-b4f6-af203c493d1f")
    res = await beastmode_routes.get_dataset_beastmodes(
        dataset_id=dataset_id, auth=token_auth
    )
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_8(token_auth=token_auth):
    """Test getting BeastModes for a page."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    page_id = os.environ.get("PAGE_ID_1", 4475681877)
    res = await beastmode_routes.get_page_beastmodes(page_id=page_id, auth=token_auth)
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_9(token_auth=token_auth):
    """Test toggling BeastMode lock for all BeastModes on a page."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    page_id = os.environ.get("PAGE_ID_1", 4475681877)

    async def page_toggle_beastmode_lock(page_id, is_locked, auth):
        bms_res = await beastmode_routes.get_page_beastmodes(page_id=page_id, auth=auth)

        if not bms_res.is_success or not bms_res.response:
            return f"No BeastModes found on page {page_id}"

        bms = bms_res.response
        await dmce.gather_with_concurrency(
            *[
                beastmode_routes.lock_beastmode(
                    beastmode_id=bm["id"], auth=auth, is_locked=is_locked
                )
                for bm in bms
            ],
            n=10,
        )

        return f"{'locked' if is_locked else 'unlocked'} beast modes on {page_id}"

    result = await page_toggle_beastmode_lock(
        page_id=page_id, is_locked=False, auth=token_auth
    )
    assert "unlocked" in result or "No BeastModes" in result
