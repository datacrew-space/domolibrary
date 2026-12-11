"""Live reads of Code Engine packages through the routes layer.

Needs a real Domo instance. Optional ids select which package and version to read:
CODEENGINE_PACKAGE_ID and CODEENGINE_VERSION_ID. Without credentials or ids the
tests skip.
"""

import os

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes.codeengine.core import (
    get_codeengine_package_by_id,
    get_codeengine_package_by_id_and_version,
    get_package_versions,
    get_packages,
)

pytestmark = pytest.mark.integration

PACKAGE_ID = os.environ.get("CODEENGINE_PACKAGE_ID")
VERSION_ID = os.environ.get("CODEENGINE_VERSION_ID")


@pytest.fixture
def token_auth() -> dmda_token.DomoTokenAuth:
    instance = os.environ.get("DOMO_INSTANCE", "")
    token = os.environ.get("DOMO_ACCESS_TOKEN", "")
    if not instance or not token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")
    return dmda_token.DomoTokenAuth(domo_instance=instance, domo_access_token=token)


async def test_get_packages_returns_a_list(token_auth):
    res = await get_packages(auth=token_auth, debug_api=False)

    assert res.is_success
    assert isinstance(res.response, list)


async def test_get_package_by_id_returns_the_package(token_auth):
    if not PACKAGE_ID:
        pytest.skip("CODEENGINE_PACKAGE_ID environment variable not set")

    res = await get_codeengine_package_by_id(
        auth=token_auth, package_id=PACKAGE_ID, debug_api=False
    )

    assert res.is_success
    assert res.response is not None


async def test_get_package_versions_returns_versions(token_auth):
    if not PACKAGE_ID:
        pytest.skip("CODEENGINE_PACKAGE_ID environment variable not set")

    res = await get_package_versions(auth=token_auth, package_id=PACKAGE_ID)

    assert res.is_success
    assert res.response is not None


async def test_get_package_by_id_and_version_returns_that_version(token_auth):
    if not PACKAGE_ID or not VERSION_ID:
        pytest.skip(
            "CODEENGINE_PACKAGE_ID and CODEENGINE_VERSION_ID environment variables not set"
        )

    res = await get_codeengine_package_by_id_and_version(
        auth=token_auth, package_id=PACKAGE_ID, version=VERSION_ID, debug_api=False
    )

    assert res.is_success
    assert res.response is not None
