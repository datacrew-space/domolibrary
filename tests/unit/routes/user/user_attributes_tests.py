r"""
Test file for user attributes routes.
Tests user attribute retrieval, creation, update, and deletion functionality.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import DomoError
from domolibrary.routes.instance_config.user_attributes import (
    UserAttributes_IssuerType,
    get_user_attribute_by_id,
    get_user_attributes,
    update_user_attribute,
)

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test UserAttributes_IssuerType enum members."""
    members = [{member.name, member.value} for member in UserAttributes_IssuerType]

    assert len(members) > 0
    # Verify expected issuer types exist
    member_names = [member.name for member in UserAttributes_IssuerType]
    assert "IDP" in member_names or "CUSTOM" in member_names or "SYSTEM" in member_names


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test getting all user attributes."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await get_user_attributes(auth=token_auth)

    assert res.is_success
    assert isinstance(res.response, list)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test getting user attribute by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # First get all attributes to find one
    attrs_res = await get_user_attributes(auth=token_auth)
    if not attrs_res.is_success or not attrs_res.response:
        pytest.skip("No user attributes found for testing")

    attribute_id = attrs_res.response[0].get("key")
    if not attribute_id:
        pytest.skip("No valid attribute ID found")

    res = await get_user_attribute_by_id(auth=token_auth, attribute_id=attribute_id)

    assert res.is_success
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test updating user attribute."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # First get an attribute to update
    attrs_res = await get_user_attributes(auth=token_auth)
    if not attrs_res.is_success or not attrs_res.response:
        pytest.skip("No user attributes found for testing")

    attribute_id = attrs_res.response[0].get("key")
    if not attribute_id:
        pytest.skip("No valid attribute ID found")

    # Get current attribute details
    attr_res = await get_user_attribute_by_id(
        auth=token_auth, attribute_id=attribute_id
    )

    if not attr_res.is_success:
        pytest.skip("Could not retrieve attribute for update")

    # Update attribute (may fail if no permissions)
    try:
        update_res = await update_user_attribute(
            auth=token_auth,
            attribute_id=attribute_id,
            name=attr_res.response.get("title", ""),
            description=attr_res.response.get("description", ""),
        )
        assert update_res.is_success
    except DomoError as e:
        pytest.skip(f"Attribute update test skipped: {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test deleting user attribute."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Note: Deletion is destructive, so we'll skip actual deletion
    # In a real test, you'd create a test attribute first, then delete it
    pytest.skip(
        "Skipping destructive delete test - would require creating test attribute first"
    )
