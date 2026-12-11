r"""
Test file for grant routes.
Tests grant retrieval functionality.
"""

import os

import pandas as pd
import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import grant as grant_routes

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test getting grants and creating DataFrame."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await grant_routes.get_grants(auth=token_auth)

    assert res.is_success
    assert isinstance(res.response, list)

    # Create DataFrame from first 5 grants
    if len(res.response) > 0:
        df = pd.DataFrame(res.response[0:5])
        assert len(df) >= 0  # May be empty, that's okay
