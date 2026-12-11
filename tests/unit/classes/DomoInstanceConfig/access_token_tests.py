r"""
Test file for DomoAccessToken class and DomoAccessTokens manager.
Tests access token retrieval and manager operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoInstanceConfig.access_token import (
    DomoAccessToken,
    DomoAccessTokens,
)
from domolibrary.client.context import RouteContext
from domolibrary.routes.access_token import AccessToken_GET_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_ACCESS_TOKEN_ID = os.environ.get("ACCESS_TOKEN_ID_1")


@pytest.mark.asyncio
async def test_accesstoken_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of access token by ID."""
    if not TEST_ACCESS_TOKEN_ID:
        pytest.skip("ACCESS_TOKEN_ID_1 not set in environment")

    access_token = await DomoAccessToken.get_by_id(
        auth=token_auth,
        access_token_id=TEST_ACCESS_TOKEN_ID,
    )

    assert access_token is not None
    assert isinstance(access_token, DomoAccessToken)
    assert access_token.id == TEST_ACCESS_TOKEN_ID


@pytest.mark.asyncio
async def test_accesstoken_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_ACCESS_TOKEN_ID:
        pytest.skip("ACCESS_TOKEN_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    access_token = await DomoAccessToken.get_by_id(
        auth=token_auth,
        access_token_id=TEST_ACCESS_TOKEN_ID,
        context=context,
    )

    assert access_token is not None


@pytest.mark.asyncio
async def test_accesstoken_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_ACCESS_TOKEN_ID:
        pytest.skip("ACCESS_TOKEN_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    access_token1 = await DomoAccessToken.get_by_id(
        auth=token_auth,
        access_token_id=TEST_ACCESS_TOKEN_ID,
        context=context1,
    )

    access_token2 = await DomoAccessToken.get_by_id(
        auth=token_auth,
        access_token_id=TEST_ACCESS_TOKEN_ID,
        context=context1,
    )

    assert access_token1.id == access_token2.id


@pytest.mark.asyncio
async def test_accesstoken_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(AccessToken_GET_Error):
        await DomoAccessToken.get_by_id(
            auth=token_auth,
            access_token_id="invalid-token-id-12345",
        )


@pytest.mark.asyncio
async def test_accesstokens_manager_get(token_auth=token_auth):
    """Test DomoAccessTokens.get() retrieves list of access tokens."""
    tokens_manager = DomoAccessTokens(auth=token_auth)
    tokens = await tokens_manager.get(maximum=5)

    assert tokens is not None
    assert isinstance(tokens, list)
    assert len(tokens) <= 5

    if len(tokens) > 0:
        assert isinstance(tokens[0], DomoAccessToken)
