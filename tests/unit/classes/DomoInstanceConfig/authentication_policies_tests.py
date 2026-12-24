"""
Tests for PasswordPolicies class (DomoInstanceConfig/authentication_policies.py).
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoInstanceConfig.authentication_policies import (
    PasswordPolicies,
)

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_password_expiration(token_auth=token_auth):
    """Test fetching the password expiration policy."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    policies = PasswordPolicies(auth=token_auth)
    result = await policies.get_password_expiration()

    assert result is policies
    assert policies.password_expiration is not None
    assert isinstance(policies.password_expiration, int)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_password_expiration_return_raw(token_auth=token_auth):
    """Test fetching the password expiration policy with return_raw=True."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    policies = PasswordPolicies(auth=token_auth)
    res = await policies.get_password_expiration(return_raw=True)

    assert res is not None
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_set_password_expiration(token_auth=token_auth):
    """Test setting and restoring the password expiration policy."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    policies = PasswordPolicies(auth=token_auth)

    # Get original value first
    await policies.get_password_expiration()
    original_value = policies.password_expiration

    try:
        # Set to 0 (disable expiration)
        result = await policies.set_password_expiration(expiration_days=0)
        assert result is policies
        assert policies.password_expiration == 0

        # Set to 365 (annual expiration)
        result = await policies.set_password_expiration(expiration_days=365)
        assert result is policies
        assert policies.password_expiration == 365
    finally:
        # Restore original value
        if original_value is not None:
            await policies.set_password_expiration(expiration_days=original_value)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_fetches_both_policies(token_auth=token_auth):
    """Test that get() fetches both reuse history and expiration."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    policies = PasswordPolicies(auth=token_auth)
    result = await policies.get()

    assert result is policies
    assert policies.password_reuse_history is not None
    assert policies.password_expiration is not None
    assert isinstance(policies.password_reuse_history, int)
    assert isinstance(policies.password_expiration, int)
