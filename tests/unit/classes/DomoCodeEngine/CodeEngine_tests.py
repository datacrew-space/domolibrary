r"""
Test file for DomoCodeEngine_Package class.
Tests CodeEngine package retrieval and operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCodeEngine.CodeEngine import DomoCodeEngine_Package
from domolibrary.client.context import RouteContext
from domolibrary.routes.codeengine.exceptions import CodeEngine_GET_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_PACKAGE_ID = os.environ.get("CODEENGINE_PACKAGE_ID_1")


@pytest.mark.asyncio
async def test_codeengine_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of CodeEngine package by ID."""
    if not TEST_PACKAGE_ID:
        pytest.skip("CODEENGINE_PACKAGE_ID_1 not set in environment")

    package = await DomoCodeEngine_Package.get_by_id(
        auth=token_auth,
        package_id=TEST_PACKAGE_ID,
    )

    assert package is not None
    assert isinstance(package, DomoCodeEngine_Package)
    assert package.id == TEST_PACKAGE_ID


@pytest.mark.asyncio
async def test_codeengine_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_PACKAGE_ID:
        pytest.skip("CODEENGINE_PACKAGE_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    package = await DomoCodeEngine_Package.get_by_id(
        auth=token_auth,
        package_id=TEST_PACKAGE_ID,
        context=context,
    )

    assert package is not None


@pytest.mark.asyncio
async def test_codeengine_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_PACKAGE_ID:
        pytest.skip("CODEENGINE_PACKAGE_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    package1 = await DomoCodeEngine_Package.get_by_id(
        auth=token_auth,
        package_id=TEST_PACKAGE_ID,
        context=context1,
    )

    package2 = await DomoCodeEngine_Package.get_by_id(
        auth=token_auth,
        package_id=TEST_PACKAGE_ID,
        context=context1,
    )

    assert package1.id == package2.id


@pytest.mark.asyncio
async def test_codeengine_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(CodeEngine_GET_Error):
        await DomoCodeEngine_Package.get_by_id(
            auth=token_auth,
            package_id="invalid-package-id-12345",
        )
