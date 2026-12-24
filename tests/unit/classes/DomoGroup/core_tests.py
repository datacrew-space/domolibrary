r"""
Test file for DomoGroup class and DomoGroups manager.
Tests group retrieval, membership management, and manager operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoGroup.core import DomoGroup, DomoGroups
from domolibrary.client.context import RouteContext
from domolibrary.routes.group import Group_GET_Error

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_GROUP_ID = os.environ.get("GROUP_ID_1")


@pytest.mark.asyncio
async def test_group_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of group by ID."""
    if not TEST_GROUP_ID:
        pytest.skip("GROUP_ID_1 not set in environment")

    group = await DomoGroup.get_by_id(
        auth=token_auth,
        group_id=int(TEST_GROUP_ID) if TEST_GROUP_ID.isdigit() else TEST_GROUP_ID,
    )

    assert group is not None
    assert isinstance(group, DomoGroup)
    assert group.auth.domo_instance == token_auth.domo_instance


@pytest.mark.asyncio
async def test_group_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_GROUP_ID:
        pytest.skip("GROUP_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    group = await DomoGroup.get_by_id(
        auth=token_auth,
        group_id=int(TEST_GROUP_ID) if TEST_GROUP_ID.isdigit() else TEST_GROUP_ID,
        context=context,
    )

    assert group is not None


@pytest.mark.asyncio
async def test_group_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_GROUP_ID:
        pytest.skip("GROUP_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    group1 = await DomoGroup.get_by_id(
        auth=token_auth,
        group_id=int(TEST_GROUP_ID) if TEST_GROUP_ID.isdigit() else TEST_GROUP_ID,
        context=context1,
    )

    group2 = await DomoGroup.get_by_id(
        auth=token_auth,
        group_id=int(TEST_GROUP_ID) if TEST_GROUP_ID.isdigit() else TEST_GROUP_ID,
        context=context1,
    )

    assert group1.id == group2.id


@pytest.mark.asyncio
async def test_group_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(Group_GET_Error):
        await DomoGroup.get_by_id(
            auth=token_auth,
            group_id=999999999,
        )


@pytest.mark.asyncio
async def test_groups_manager_get(token_auth=token_auth):
    """Test DomoGroups.get() retrieves list of groups."""
    groups_manager = DomoGroups(auth=token_auth)
    groups = await groups_manager.get(maximum=5)

    assert groups is not None
    assert isinstance(groups, list)
    assert len(groups) <= 5

    if len(groups) > 0:
        assert isinstance(groups[0], DomoGroup)
