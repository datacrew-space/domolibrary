r"""
Test file for DomoError and RouteError exception classes.
Tests exception creation, error messages, and exception handling.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.base.exceptions as dmde
from domolibrary.auth import token as dmda_token

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_domo_error_creation():
    """Test that DomoError can be created with required parameters."""
    error = dmde.DomoError(
        entity_id="ds_123",
        function_name="create_dataset",
        status=403,
        message="invalid path",
    )

    assert error.entity_id == "ds_123"
    assert error.function_name == "create_dataset"
    assert error.status == 403
    assert error.message == "invalid path"
    assert "invalid path" in str(error)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_domo_error_raises():
    """Test that DomoError can be raised and caught."""
    with pytest.raises(dmde.DomoError) as exc_info:
        raise dmde.DomoError(
            entity_id="ds_123",
            function_name="create_dataset",
            status=403,
            message="invalid path",
        )

    assert exc_info.value.entity_id == "ds_123"
    assert exc_info.value.status == 403
    assert "invalid path" in str(exc_info.value)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_route_error_creation(token_auth=token_auth):
    """Test that RouteError can be created with response data."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    # Create a mock response
    from domolibrary.client.response import ResponseGetData

    mock_response = ResponseGetData(
        status=200,
        response={"data": "test"},
        is_success=True,
    )
    mock_response.response = "hello world"

    error = dmde.RouteError(
        res=mock_response,
        entity_id="user_123",
        function_name="get_all_users",
    )

    assert error.entity_id == "user_123"
    assert error.function_name == "get_all_users"
    assert error.res.status == 200
    assert "get_all_users" in str(error)
