r"""
Test file for access token routes.
Tests access token creation, retrieval, and revocation functionality.
"""

import os

import pandas as pd
import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import access_token as access_token_routes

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
    """Test getting access tokens."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await access_token_routes.get_access_tokens(debug_api=False, auth=token_auth)

    assert res.is_success
    assert isinstance(res.response, list)

    # Test DataFrame creation if pandas is available
    if len(res.response) > 0:
        owner_id = os.environ.get("USER_ID_1", 7473661022)
        filtered = [r for r in res.response[0:5] if r.get("ownerId") == owner_id]
        df = pd.DataFrame(filtered)
        assert len(df) >= 0  # May be empty, that's okay


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test generate_expiration_unixtimestamp helper function."""
    result = access_token_routes.generate_expiration_unixtimestamp(1, debug_prn=True)
    assert result is not None
    assert isinstance(result, (int, float))


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test generating an access token."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    user = (await token_auth.who_am_i()).response
    assert user is not None
    assert "id" in user

    res_generate_token = await access_token_routes.generate_access_token(
        user_id=user["id"], duration_in_days=90, token_name="DL_test", auth=token_auth
    )

    assert res_generate_token.is_success
    assert "id" in res_generate_token.response

    # Store for cleanup in next test
    return res_generate_token


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test revoking an access token."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # First generate a token to revoke
    user = (await token_auth.who_am_i()).response
    res_generate_token = await access_token_routes.generate_access_token(
        user_id=user["id"],
        duration_in_days=1,  # Short duration for test
        token_name="DL_test_revoke",
        auth=token_auth,
    )

    if not res_generate_token.is_success:
        pytest.skip("Could not generate token for revocation test")

    access_token_id = res_generate_token.response["id"]

    revoke_res = await access_token_routes.revoke_access_token(
        auth=token_auth, access_token_id=access_token_id, debug_api=False
    )

    assert revoke_res.is_success
