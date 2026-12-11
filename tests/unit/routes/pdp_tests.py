r"""
Test file for PDP (Policy Decision Point) routes.
Tests PDP-related functionality.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda

load_dotenv()

# Setup authentication for tests
token_auth = dmda.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_token_auth(token_auth=token_auth):
    """Test token authentication creation."""
    assert token_auth.domo_instance is not None
