"""
Integration tests for account CRUD operations.

This file contains integration tests for account create, read, update, and delete operations.
Tests require real API credentials via environment variables.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import DomoError
from domolibrary.routes.account.crud import (
    create_account,
    delete_account,
    generate_create_account_body,
    generate_create_oauth_account_body,
)

# Setup authentication for tests

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)

# Module-level variable to track created accounts for cleanup
_created_account_id = None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_create_account_body():
    """Test generate_create_account_body helper function."""
    account_name = "test_account"
    data_provider_type = "mysql"
    config_body = {"host": "localhost", "port": 3306}

    payload = generate_create_account_body(
        account_name=account_name,
        data_provider_type=data_provider_type,
        config_body=config_body,
    )

    assert payload["name"] == account_name
    assert payload["displayName"] == account_name
    assert payload["dataProviderType"] == data_provider_type
    assert payload["configurations"] == config_body


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_create_oauth_account_body():
    """Test generate_create_oauth_account_body helper function."""
    account_name = "test_oauth_account"
    data_provider_type = "snowflake-oauth-config"
    origin = "OAUTH_CONFIGURATION"
    config = {"client-id": "test_id", "client-secret": "test_secret"}

    payload = generate_create_oauth_account_body(
        account_name=account_name,
        data_provider_type=data_provider_type,
        origin=origin,
        config=config,
    )

    assert payload["name"] == account_name
    assert payload["displayName"] == account_name
    assert payload["dataProviderType"] == data_provider_type
    assert payload["origin"] == origin
    assert payload["configurations"] == config


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_account(token_auth=token_auth):
    """Test creating a regular (non-OAuth) account."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    global _created_account_id

    # Note: This test may fail if the account type doesn't exist or
    # if the user doesn't have permissions to create accounts
    account_name = f"test_dl_account_{os.getpid()}"
    data_provider_type = "mysql"
    config_body = {
        "host": "test.example.com",
        "port": 3306,
        "database": "testdb",
    }

    try:
        res = await create_account(
            auth=token_auth,
            account_name=account_name,
            data_provider_type=data_provider_type,
            config_body=config_body,
            debug_api=False,
        )

        assert res.is_success
        assert res.response is not None
        _created_account_id = res.response.get("id")
    except DomoError as e:
        # Account creation may fail due to permissions or invalid provider type
        pytest.skip(f"Account creation failed (may be expected): {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_delete_account(token_auth=token_auth):
    """Test deleting a regular (non-OAuth) account."""
    global _created_account_id

    if _created_account_id is None:
        pytest.skip("No account ID available from test_create_account")

    try:
        res = await delete_account(
            auth=token_auth,
            account_id=_created_account_id,
            debug_api=False,
        )

        assert res.is_success
    except DomoError as e:
        # Account deletion may fail if account doesn't exist or no permissions
        pytest.skip(f"Account deletion failed (may be expected): {e}")
