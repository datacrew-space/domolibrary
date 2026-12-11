r"""
Test file for enterprise apps routes.
Tests enterprise app design retrieval, version management, and permissions.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.base.exceptions as dmde
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import DomoError
from domolibrary.routes import enterprise_apps as enterprise_apps_routes

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token authentication for secondary instance."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Use secondary instance if available, otherwise use regular instance
    secondary_instance = os.environ.get(
        "DOMO_SECONDARY_INSTANCE", token_auth.domo_instance
    )
    secondary_token = os.environ.get(
        "DOMO_SECONDARY_ACCESS_TOKEN", token_auth.domo_access_token
    )

    auth = dmda_token.DomoTokenAuth(
        domo_instance=secondary_instance,
        domo_access_token=secondary_token,
    )

    result = await auth.print_is_token()
    assert result is True


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test getting all enterprise app designs."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    try:
        res = await enterprise_apps_routes.get_all_designs(
            auth=token_auth, debug_api=False, return_raw=True
        )
        assert res.is_success
        assert isinstance(res.response, list)
    except dmde.RouteError as e:
        pytest.skip(f"Could not retrieve designs: {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test finding enterprise app design with domoapp cards."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # First get all apps
    try:
        res = await enterprise_apps_routes.get_all_designs(
            auth=token_auth, debug_api=False, return_raw=True
        )
        if not res.is_success or not res.response:
            pytest.skip("No app designs found")

        all_apps = res.response

        # Find an enterprise app with domoapp cards
        design_id_enterprise = None
        for app in all_apps:
            if app.get("referencingCards") and any(
                card
                for card in app.get("referencingCards")
                if card.get("type") == "domoapp"
            ):
                design_id_enterprise = app["id"]
                break

        if not design_id_enterprise:
            pytest.skip("No enterprise app with domoapp cards found")

        assert design_id_enterprise is not None
        return design_id_enterprise
    except dmde.RouteError as e:
        pytest.skip(f"Could not retrieve designs: {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test getting design by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a design ID from previous test or environment
    design_id = os.environ.get("DESIGN_ID_1")
    if not design_id:
        # Try to find one
        res = await enterprise_apps_routes.get_all_designs(
            auth=token_auth, return_raw=True
        )
        if res.is_success and res.response:
            design_id = res.response[0].get("id")
        else:
            pytest.skip("No design ID available for testing")

    res = await enterprise_apps_routes.get_design_by_id(
        auth=token_auth, design_id=design_id, debug_api=False
    )
    assert res.is_success
    assert res.response is not None
    assert "id" in res.response


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test getting design versions."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a design ID
    design_id = os.environ.get("DESIGN_ID_1")
    if not design_id:
        res = await enterprise_apps_routes.get_all_designs(
            auth=token_auth, return_raw=True
        )
        if res.is_success and res.response:
            design_id = res.response[0].get("id")
        else:
            pytest.skip("No design ID available for testing")

    res = await enterprise_apps_routes.get_design_versions(
        auth=token_auth,
        design_id=design_id,
    )
    assert res.is_success
    assert isinstance(res.response, list)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_6(token_auth=token_auth):
    """Test getting design permissions and adding admin."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Get a design ID
    design_id = os.environ.get("DESIGN_ID_1")
    if not design_id:
        res = await enterprise_apps_routes.get_all_designs(
            auth=token_auth, return_raw=True
        )
        if res.is_success and res.response:
            design_id = res.response[0].get("id")
        else:
            pytest.skip("No design ID available for testing")

    try:
        # Get permissions
        perms_res = await enterprise_apps_routes.get_design_owners(
            design_id=design_id, auth=token_auth
        )
        assert perms_res.is_success

        # Get current user
        user = (await token_auth.who_am_i()).response
        assert "id" in user

        # Add admin (may fail if already admin or no permissions)
        try:
            admin_res = await enterprise_apps_routes.add_design_admin(
                design_id=design_id,
                auth=token_auth,
                user_ids=[user["id"]],
                debug_api=True,
            )
            assert admin_res.is_success
        except DomoError as e:
            # May fail due to permissions
            pytest.skip(f"Could not add admin: {e}")
    except DomoError as e:
        pytest.skip(f"Test skipped: {e}")
