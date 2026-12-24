"""
Integration tests for account sharing operations.

This file contains integration tests for account sharing and access management.
Tests require real API credentials via environment variables.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import DomoError
from domolibrary.routes.account.access import (
    AccountAccess,
    AccountAccess_v1,
    generate_share_account_payload,
    generate_share_account_v1_payload,
    generate_share_account_v2_payload,
    share_account,
    share_account_v1,
)

# Setup authentication for tests

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_share_account_v1_payload():
    """Test generate_share_account_v1_payload helper function."""
    user_id = 12345
    access_level = AccountAccess_v1.CAN_VIEW

    payload = generate_share_account_v1_payload(
        user_id=user_id, access_level=access_level
    )

    assert payload["type"] == "USER"
    assert payload["id"] == user_id
    assert payload["permissions"] == [access_level.value]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_share_account_v2_payload_with_user():
    """Test generate_share_account_v2_payload with user_id."""
    user_id = 12345
    access_level = AccountAccess.CAN_VIEW

    payload = generate_share_account_v2_payload(
        access_level=access_level, user_id=user_id
    )

    assert payload["type"] == "USER"
    assert payload["id"] == str(user_id)
    assert payload["accessLevel"] == access_level.value


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_share_account_v2_payload_with_group():
    """Test generate_share_account_v2_payload with group_id."""
    group_id = 67890
    access_level = AccountAccess.CAN_EDIT

    payload = generate_share_account_v2_payload(
        access_level=access_level, group_id=group_id
    )

    assert payload["type"] == "GROUP"
    assert payload["id"] == group_id
    assert payload["accessLevel"] == access_level.value


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_share_account_payload_v1():
    """Test generate_share_account_payload with v1 access level."""
    user_id = 12345
    access_level = AccountAccess_v1.CAN_VIEW

    payload = generate_share_account_payload(
        access_level=access_level, user_id=user_id, use_v1_api=True
    )

    assert payload["type"] == "USER"
    assert payload["id"] == user_id
    assert "permissions" in payload


@pytest.mark.unit
@pytest.mark.asyncio
async def test_generate_share_account_payload_v2():
    """Test generate_share_account_payload with v2 access level."""
    user_id = 12345
    access_level = AccountAccess.CAN_VIEW

    payload = generate_share_account_payload(access_level=access_level, user_id=user_id)

    assert payload["type"] == "USER"
    assert payload["id"] == str(user_id)
    assert payload["accessLevel"] == access_level.value


@pytest.mark.integration
@pytest.mark.asyncio
async def test_share_account_v1(token_auth=token_auth):
    """Test sharing account using v1 API."""
    account_id = 71
    user_id = 776925432

    payload = generate_share_account_v1_payload(
        user_id=user_id, access_level=AccountAccess_v1.CAN_VIEW
    )

    try:
        res = await share_account_v1(
            auth=token_auth,
            account_id=account_id,
            share_payload=payload,
            debug_api=False,
        )

        assert res.is_success
    except DomoError as e:
        # Sharing may fail if account doesn't exist or no permissions
        pytest.skip(f"Account sharing failed (may be expected): {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_share_account_v2(token_auth=token_auth):
    """Test sharing account using v2 API."""
    account_id = 71
    user_id = 776925432

    payload = generate_share_account_v2_payload(
        access_level=AccountAccess.CAN_VIEW, user_id=user_id
    )

    try:
        res = await share_account(
            auth=token_auth,
            account_id=account_id,
            share_payload=payload,
            debug_api=False,
        )

        assert res.is_success
    except DomoError as e:
        # Sharing may fail if account doesn't exist or no permissions
        pytest.skip(f"Account sharing failed (may be expected): {e}")
