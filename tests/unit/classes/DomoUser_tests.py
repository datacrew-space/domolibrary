r"""
Test file for DomoUser class and DomoUsers manager.
Tests user retrieval, CRUD operations, and manager operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoUser import DomoUser, DomoUsers
from domolibrary.client.context import RouteContext
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.user.exceptions import User_GET_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_USER_ID = os.environ.get("USER_ID_1")


@pytest.mark.asyncio
async def test_user_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of user by ID."""
    if not TEST_USER_ID:
        pytest.skip("USER_ID_1 not set in environment")

    user = await DomoUser.get_by_id(
        auth=token_auth,
        user_id=TEST_USER_ID,
    )

    assert user is not None
    assert isinstance(user, DomoUser)
    assert user.id == TEST_USER_ID
    assert user.auth.domo_instance == token_auth.domo_instance


@pytest.mark.asyncio
async def test_user_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_USER_ID:
        pytest.skip("USER_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    user = await DomoUser.get_by_id(
        auth=token_auth,
        user_id=TEST_USER_ID,
        context=context,
    )

    assert user is not None
    assert user.id == TEST_USER_ID


@pytest.mark.asyncio
async def test_user_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_USER_ID:
        pytest.skip("USER_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    user1 = await DomoUser.get_by_id(
        auth=token_auth,
        user_id=TEST_USER_ID,
        context=context1,
    )

    user2 = await DomoUser.get_by_id(
        auth=token_auth,
        user_id=TEST_USER_ID,
        context=context1,
    )

    assert user1.id == user2.id


@pytest.mark.asyncio
async def test_user_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(User_GET_Error):
        await DomoUser.get_by_id(
            auth=token_auth,
            user_id="invalid-user-id-12345",
        )


@pytest.mark.asyncio
async def test_user_get_by_id_return_raw(token_auth=token_auth):
    """Test return_raw parameter."""
    if not TEST_USER_ID:
        pytest.skip("USER_ID_1 not set in environment")

    res = await DomoUser.get_by_id(
        auth=token_auth,
        user_id=TEST_USER_ID,
        return_raw=True,
    )

    assert isinstance(res, ResponseGetData)
    assert res.is_success


@pytest.mark.asyncio
async def test_users_manager_get(token_auth=token_auth):
    """Test DomoUsers.get() retrieves list of users."""
    users_manager = DomoUsers(auth=token_auth)
    users = await users_manager.get(maximum=5)

    assert users is not None
    assert isinstance(users, list)
    assert len(users) <= 5

    if len(users) > 0:
        assert isinstance(users[0], DomoUser)
