r"""
Test file for role routes.
Tests role CRUD operations including creation, deletion, and default role setting.
"""

import asyncio
import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import role as role_routes

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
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
    """Test role creation and deletion."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get all roles
    role_ls_res = await role_routes.get_roles(auth=token_auth)
    assert role_ls_res.is_success

    # Find or create test role
    role = next(
        (role for role in role_ls_res.response if role.get("name") == "test_delete"),
        None,
    )

    if not role:
        create_res = await role_routes.create_role(
            name="test_delete",
            description="test_delete",
            auth=token_auth,
            debug_api=False,
        )
        assert create_res.is_success
        role = create_res.response

    assert role is not None
    assert "id" in role

    # Wait a bit for role to be fully created
    await asyncio.sleep(3)

    # Delete the role
    delete_res = await role_routes.delete_role(
        auth=token_auth, role_id=role["id"], debug_api=False
    )
    assert delete_res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test setting default role."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # First get the default role
    default_role_res = await role_routes.get_default_role(auth=token_auth)
    if not default_role_res.is_success:
        pytest.skip("Could not retrieve default role")

    role_id = str(default_role_res.response)

    # Set it again (should be idempotent)
    set_res = await role_routes.set_default_role(
        auth=token_auth,
        role_id=role_id,
        debug_api=False,
    )
    assert set_res.is_success
