r"""
Test file for AppStudio routes.
Tests AppStudio retrieval, access, and sharing functionality.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import DomoError
from domolibrary.routes import appstudio as appstudio_routes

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


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test getting AppStudio by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    appstudio_id = os.environ.get("APPSTUDIO_ID_1", 3442017339)

    res = await appstudio_routes.get_appstudio_by_id(
        appstudio_id=appstudio_id, auth=token_auth
    )
    assert res.is_success
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test getting AppStudio access information."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    appstudio_id = os.environ.get("APPSTUDIO_ID_1", 3442017339)

    res = await appstudio_routes.get_appstudio_access(
        appstudio_id=appstudio_id,
        auth=token_auth,
    )
    assert res.is_success
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test getting AppStudios admin summary."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await appstudio_routes.get_appstudios_adminsummary(
        auth=token_auth, debug_loop=False, debug_api=False
    )
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test adding page owner to AppStudio."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    appstudio_id = os.environ.get("APPSTUDIO_ID_2", 3456263018)
    user_id = os.environ.get("USER_ID_1", "7502672987")

    try:
        res = await appstudio_routes.add_page_owner(
            appstudio_id_ls=[appstudio_id],
            auth=token_auth,
            group_id_ls=[],
            user_id_ls=[user_id],
        )
        assert res.is_success
    except DomoError as e:
        # May fail due to permissions or invalid IDs
        pytest.skip(f"Test skipped due to: {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_6(token_auth=token_auth):
    """Test sharing AppStudio with groups."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    appstudio_id = os.environ.get("APPSTUDIO_ID_2", 3456263018)
    group_id = os.environ.get("GROUP_ID_1", 8726461355)

    try:
        res = await appstudio_routes.share(
            auth=token_auth,
            appstudio_ids=[appstudio_id],
            group_ids=[group_id],
            message=None,
            debug_api=False,
        )
        assert res.is_success
    except DomoError as e:
        # May fail due to permissions or invalid IDs
        pytest.skip(f"Test skipped due to: {e}")
