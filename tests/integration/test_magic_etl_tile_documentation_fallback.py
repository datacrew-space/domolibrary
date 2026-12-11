"""Live smoke test of the Magic ETL tile-documentation route fallback path.

The v2 route is preferred; v1 is the explicit fallback. This reads both from a real tenant so a
tenant that drops v2 (or v1) is caught here. Needs DOMO_INSTANCE and DOMO_ACCESS_TOKEN; skips without.
"""

import os

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes.dataflow.magic_etl_tile_documentation import (
    get_magic_etl_tile_documentation,
    get_magic_etl_tile_documentation_v1,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def token_auth() -> dmda_token.DomoTokenAuth:
    instance = os.environ.get("DOMO_INSTANCE", "")
    token = os.environ.get("DOMO_ACCESS_TOKEN", "")
    if not instance or not token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    return dmda_token.DomoTokenAuth(domo_instance=instance, domo_access_token=token)


async def test_v2_tile_documentation_is_readable(token_auth):
    res = await get_magic_etl_tile_documentation(auth=token_auth, debug_api=False)

    assert res.is_success
    assert res.response


async def test_v1_fallback_tile_documentation_is_readable(token_auth):
    res = await get_magic_etl_tile_documentation_v1(auth=token_auth, debug_api=False)

    assert res.is_success
    assert res.response
