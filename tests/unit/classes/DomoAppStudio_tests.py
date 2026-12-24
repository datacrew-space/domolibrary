r"""
Test file for DomoAppStudio class.
Tests AppStudio retrieval and operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoAppStudio.core import DomoAppStudio
from domolibrary.client.context import RouteContext
from domolibrary.routes.appstudio import AppStudio_GET_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_APPSTUDIO_ID = os.environ.get("APPSTUDIO_ID_1")


@pytest.mark.asyncio
async def test_appstudio_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of AppStudio by ID."""
    if not TEST_APPSTUDIO_ID:
        pytest.skip("APPSTUDIO_ID_1 not set in environment")

    appstudio = await DomoAppStudio.get_by_id(
        auth=token_auth,
        appstudio_id=TEST_APPSTUDIO_ID,
    )

    assert appstudio is not None
    assert isinstance(appstudio, DomoAppStudio)
    assert appstudio.id == TEST_APPSTUDIO_ID


@pytest.mark.asyncio
async def test_appstudio_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_APPSTUDIO_ID:
        pytest.skip("APPSTUDIO_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    appstudio = await DomoAppStudio.get_by_id(
        auth=token_auth,
        appstudio_id=TEST_APPSTUDIO_ID,
        context=context,
    )

    assert appstudio is not None


@pytest.mark.asyncio
async def test_appstudio_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_APPSTUDIO_ID:
        pytest.skip("APPSTUDIO_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    appstudio1 = await DomoAppStudio.get_by_id(
        auth=token_auth,
        appstudio_id=TEST_APPSTUDIO_ID,
        context=context1,
    )

    appstudio2 = await DomoAppStudio.get_by_id(
        auth=token_auth,
        appstudio_id=TEST_APPSTUDIO_ID,
        context=context1,
    )

    assert appstudio1.id == appstudio2.id


@pytest.mark.asyncio
async def test_appstudio_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(AppStudio_GET_Error):
        await DomoAppStudio.get_by_id(
            auth=token_auth,
            appstudio_id="invalid-appstudio-id-12345",
        )
