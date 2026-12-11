r"""
Test file for Remote Domo Stats job functionality.
Updated to work with current codebase.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", "test-instance"),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", "test-token"),
)


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("ALPHA_ACCESS_TOKEN"),
    reason="ALPHA_ACCESS_TOKEN not set in environment",
)
async def test_alpha_auth_for_remote_domo_stats(token_auth=token_auth):
    """Test that alpha authentication can be created for Remote Domo Stats."""
    alpha_auth = dmda_token.DomoTokenAuth(
        domo_instance="alpha-instance",
        domo_access_token=os.environ["ALPHA_ACCESS_TOKEN"],
    )
    assert alpha_auth is not None
    assert alpha_auth.domo_instance == "alpha-instance"
