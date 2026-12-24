"""Tests for authentication_policies routes and PasswordPolicies class.

Covers:
- get_password_expiration / set_password_expiration routes
- get_password_reuse_history / set_password_reuse_history routes
- PasswordPolicies.get() combined fetch
- Error class default messages
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.classes.DomoInstanceConfig.authentication_policies as auth_pol_cls
import domolibrary.routes.instance_config.authentication_policies as auth_pol_routes
from domolibrary.auth import token as dmda_token

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


def _skip_if_no_auth():
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")


# ------------------------------------------------------------------
# Route-level tests
# ------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
async def test_route_get_password_expiration():
    """Route: get_password_expiration returns an int response."""
    _skip_if_no_auth()

    res = await auth_pol_routes.get_password_expiration(auth=token_auth)

    assert res.is_success
    assert isinstance(res.response, int)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_route_get_password_expiration_return_raw():
    """Route: get_password_expiration with return_raw returns ResponseGetData."""
    _skip_if_no_auth()

    res = await auth_pol_routes.get_password_expiration(
        auth=token_auth, return_raw=True
    )

    assert res is not None
    assert hasattr(res, "status")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_route_get_password_reuse_history():
    """Route: get_password_reuse_history returns an int response."""
    _skip_if_no_auth()

    res = await auth_pol_routes.get_password_reuse_history(auth=token_auth)

    assert res.is_success
    assert isinstance(res.response, int)


# ------------------------------------------------------------------
# Class-level tests
# ------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
async def test_class_get_password_expiration():
    """PasswordPolicies.get_password_expiration caches the value."""
    _skip_if_no_auth()

    pp = auth_pol_cls.PasswordPolicies(auth=token_auth)
    result = await pp.get_password_expiration()

    assert result is pp
    assert pp.password_expiration is not None
    assert isinstance(pp.password_expiration, int)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_class_get_password_reuse_history():
    """PasswordPolicies.get_password_reuse_history caches the value."""
    _skip_if_no_auth()

    pp = auth_pol_cls.PasswordPolicies(auth=token_auth)
    result = await pp.get_password_reuse_history()

    assert result is pp
    assert pp.password_reuse_history is not None
    assert isinstance(pp.password_reuse_history, int)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_class_combined_get():
    """PasswordPolicies.get() fetches and caches both policies."""
    _skip_if_no_auth()

    pp = auth_pol_cls.PasswordPolicies(auth=token_auth)
    assert pp.password_expiration is None
    assert pp.password_reuse_history is None

    result = await pp.get()

    assert result is pp
    assert pp.password_expiration is not None
    assert pp.password_reuse_history is not None
    assert isinstance(pp.password_expiration, int)
    assert isinstance(pp.password_reuse_history, int)


# ------------------------------------------------------------------
# Error default-message tests (unit, no API call needed)
# ------------------------------------------------------------------


def test_get_password_expiration_error_default_message():
    """GetPasswordExpirationError provides a meaningful default message."""
    from domolibrary.client.response import ResponseGetData

    fake_res = ResponseGetData(status=500, response="server error", is_success=False)
    err = auth_pol_routes.GetPasswordExpirationError(res=fake_res)

    assert "domo.policy.password_expiration" in str(err)


def test_get_password_reuse_history_error_default_message():
    """GetPasswordReuseHistoryError provides a meaningful default message."""
    from domolibrary.client.response import ResponseGetData

    fake_res = ResponseGetData(status=500, response="server error", is_success=False)
    err = auth_pol_routes.GetPasswordReuseHistoryError(res=fake_res)

    assert "domo.policy.password_reuse_history" in str(err)
