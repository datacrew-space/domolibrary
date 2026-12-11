r"""
Test file for DomoIntegration class.
Tests integration retrieval and operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import RouteError
from domolibrary.classes.DomoIntegration import DomoIntegration
from domolibrary.client.context import RouteContext

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_INTEGRATION_ID = os.environ.get("INTEGRATION_ID_1")


@pytest.mark.asyncio
async def test_integration_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of integration by ID."""
    if not TEST_INTEGRATION_ID:
        pytest.skip("INTEGRATION_ID_1 not set in environment")

    integration = await DomoIntegration.get_by_id(
        auth=token_auth,
        integration_id=TEST_INTEGRATION_ID,
    )

    assert integration is not None
    assert isinstance(integration, DomoIntegration)
    assert integration.id == TEST_INTEGRATION_ID


@pytest.mark.asyncio
async def test_integration_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_INTEGRATION_ID:
        pytest.skip("INTEGRATION_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    integration = await DomoIntegration.get_by_id(
        auth=token_auth,
        integration_id=TEST_INTEGRATION_ID,
        context=context,
    )

    assert integration is not None


@pytest.mark.asyncio
async def test_integration_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_INTEGRATION_ID:
        pytest.skip("INTEGRATION_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    integration1 = await DomoIntegration.get_by_id(
        auth=token_auth,
        integration_id=TEST_INTEGRATION_ID,
        context=context1,
    )

    integration2 = await DomoIntegration.get_by_id(
        auth=token_auth,
        integration_id=TEST_INTEGRATION_ID,
        context=context1,
    )

    assert integration1.id == integration2.id


@pytest.mark.asyncio
async def test_integration_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(RouteError):
        await DomoIntegration.get_by_id(
            auth=token_auth,
            integration_id="invalid-integration-id-12345",
        )
