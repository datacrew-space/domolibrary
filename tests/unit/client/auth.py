"""
Comprehensive tests for domolibrary.client.auth using the test harness.
"""

import os

from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token

load_dotenv()


async def test_domo_auth_who_am_i():
    """Test DomoAuth who_am_i method."""
    domo_auth = dmda_token.DomoTokenAuth(
        domo_access_token=os.getenv("DOMO_ACCESS_TOKEN"),
        domo_instance=os.getenv("DOMO_INSTANCE"),
    )

    res = await domo_auth.who_am_i()

    return res.is_success
