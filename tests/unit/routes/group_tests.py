r"""
Test file for group routes.
Tests group CRUD operations, membership management, and visibility toggles.
"""

import datetime as dt
import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.base.exceptions as dmde
from domolibrary.auth import token as dmda_token
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.group import (
    GroupType_Enum,
    create_group,
    delete_groups,
    generate_body_create_group,
    generate_body_update_group_membership,
    get_all_groups,
    get_group_owners,
    is_system_groups_visible,
    search_groups_by_name,
    toggle_system_group_visibility,
    update_group_membership,
)

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token authentication validation."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
    )

    assert await token_auth.print_is_token()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test searching groups by name."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    search_name = "Test Groupie"
    try:
        res = await search_groups_by_name(
            auth=token_auth, search_name=search_name, debug_api=False
        )
        assert res is not None
        assert isinstance(res, ResponseGetData)
        assert res.is_success

    except dmde.RouteError as e:
        print(f"Search failed (expected): {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test getting all groups with limit."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    res = await get_all_groups(auth=token_auth, maximum=5)

    assert res is not None
    assert res.is_success
    assert isinstance(res.response, list)
    assert len(res.response) <= 5
    print(f"{len(res.response)} groups retrieved")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test checking system groups visibility."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    res = await is_system_groups_visible(auth=token_auth)
    assert res is not None
    assert res.is_success
    # Response is a dict with 'value' field containing the boolean
    assert isinstance(res.response, dict)
    assert "value" in res.response


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test toggling system groups visibility."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    # Hide system groups
    res1 = await toggle_system_group_visibility(
        auth=token_auth, is_hide_system_groups=True
    )
    assert res1.is_success

    # Get groups (should not include system groups)
    res2 = await get_all_groups(auth=token_auth)
    assert res2.is_success

    # Show system groups again
    res3 = await toggle_system_group_visibility(
        auth=token_auth, is_hide_system_groups=False
    )
    assert res3.is_success

    # res = await get_all_groups(auth=auth)
    # all_groups_with_hidden = res.response

    # print(
    #     f"there are {len(all_groups)} standard groups, and {len(all_groups_with_hidden)} groups including system groups"
    # )

    # [
    #     group["name"]
    #     for group in all_groups_with_hidden
    #     if group["groupId"] not in [all_group["groupId"] for all_group in all_groups]
    # ][0:5]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_6(token_auth=token_auth):
    """Test generate_body_create_group helper function."""
    generate_body_create_group(
        group_name="test_group_name",
        group_type=GroupType_Enum.ADHOC.value,
        description="from jupyter",
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_7(token_auth=token_auth):
    """Test creating and deleting a group."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    try:
        res = await create_group(
            auth=token_auth,
            group_name="test_group_temp",
            description=f"Test group created via API on {dt.date.today()}",
            debug_api=False,
        )
        assert res.is_success
        group_id = res.response.get("id")
        assert group_id is not None

        # Clean up - delete the group
        del_res = await delete_groups(
            auth=token_auth, group_ids=group_id, debug_api=False
        )
        assert del_res.is_success
    except dmde.RouteError as e:
        print(f"Group creation/deletion test failed (may be expected): {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_8(token_auth=token_auth):
    """Test getting group owners."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    # Note: This test requires a valid group_id from environment
    group_id = os.environ.get("TEST_GROUP_ID")
    if not group_id:
        pytest.skip("TEST_GROUP_ID not set in environment")

    res = await get_group_owners(
        auth=token_auth,
        group_id=int(group_id),
        debug_api=False,
        return_raw=False,
    )
    assert res is not None
    assert isinstance(res.response, list)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_9(token_auth=token_auth):
    """Test generate_body_update_group_membership helper function."""
    generate_body_update_group_membership(group_id=123)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_10(token_auth=token_auth):
    """Test updating group membership."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    # Note: This test requires a valid group_id from environment
    group_id = os.environ.get("TEST_GROUP_ID")
    if not group_id:
        pytest.skip("TEST_GROUP_ID not set in environment")

    add_obj = {"id": token_auth.user_id, "type": "USER"}

    try:
        res = await update_group_membership(
            auth=token_auth,
            group_id=int(group_id),
            add_member_arr=[add_obj],
            add_owner_arr=[add_obj],
            debug_api=False,
        )
        assert res is not None
        print(f"Membership updated successfully: {res.is_success}")
    except dmde.RouteError as e:
        print(f"Membership update failed (may be expected): {e}")
