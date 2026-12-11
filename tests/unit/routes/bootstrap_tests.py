r"""
Test file for bootstrap routes.
Tests bootstrap information retrieval including customer ID and features.
Note: Bootstrap routes require DomoFullAuth, not DomoTokenAuth.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import full as dmda_full
from domolibrary.auth import token as dmda_token
from domolibrary.routes import bootstrap as bootstrap_routes

load_dotenv()

# Setup authentication for tests
# Note: Bootstrap routes require DomoFullAuth
domo_instance = os.environ.get("DOMO_INSTANCE", "")
domo_username = os.environ.get("DOMO_USERNAME", "")
domo_password = os.environ.get("DOMO_PASSWORD", "")

# Try to create FullAuth if credentials are available
if domo_instance and domo_username and domo_password:
    full_auth = dmda_full.DomoFullAuth(
        domo_instance=domo_instance,
        domo_username=domo_username,
        domo_password=domo_password,
    )
else:
    full_auth = None

# Also create token auth for tests that don't need bootstrap
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=domo_instance,
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test getting bootstrap customer ID."""
    if not full_auth:
        pytest.skip(
            "DOMO_USERNAME and DOMO_PASSWORD not set (required for bootstrap routes)"
        )

    res = await bootstrap_routes.get_bootstrap_customerid(auth=full_auth)
    assert res.is_success
    assert res.response is not None
    assert isinstance(res.response, str)
