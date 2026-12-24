r"""
Test file for activity log routes.
Tests activity log search and retrieval functionality.
"""

import datetime as dt
import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import activity_log as activity_log_routes
from domolibrary.utils import convert

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test searching activity log for PAGE object type."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    end_datetime = dt.datetime.today()
    start_datetime = end_datetime - dt.timedelta(days=100)

    page_res = await activity_log_routes.search_activity_log(
        object_type="PAGE",
        start_time=convert.convert_datetime_to_epoch_millisecond(start_datetime),
        end_time=convert.convert_datetime_to_epoch_millisecond(end_datetime),
        auth=token_auth,
        debug_loop=False,
        debug_api=False,
    )

    assert page_res is not None
    assert page_res.is_success
    assert isinstance(page_res.response, list)
