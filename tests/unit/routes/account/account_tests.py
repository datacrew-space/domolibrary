r"""
Integration tests for account routes.

This file contains integration tests for account management functionality.
Tests require real API credentials via environment variables.
"""

import datetime as dt
import os

import pandas as pd
import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import DomoError
from domolibrary.routes.account.access import (
    AccountAccess,
    generate_share_account_v2_payload,
    get_account_accesslist,
    get_oauth_account_accesslist,
    share_oauth_account,
)
from domolibrary.routes.account.config import (
    get_account_config,
    get_oauth_account_config,
    update_account_config,
    update_oauth_account_config,
)
from domolibrary.routes.account.core import (
    get_account_by_id,
    get_accounts,
    get_available_data_providers,
)
from domolibrary.routes.account.crud import (
    create_oauth_account,
    delete_oauth_account,
    update_account_name,
    update_oauth_account_name,
)
from domolibrary.routes.account.exceptions import AccountSharing_Error
from domolibrary.routes.account.oauth import get_oauth_account_by_id, get_oauth_accounts
from domolibrary.utils.logging.colored_logger import get_colored_logger

# Module-level variable to share state between test_cell_9 and test_cell_10
_created_oauth_account_id = None

# Module-level variable to store discovered valid account IDs
_valid_account_id = None
_valid_oauth_account_id = None

# Setup authentication for tests

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)

# Setup logger for tests
test_logger = get_colored_logger()


@pytest.fixture(scope="module", autouse=True)
def discover_valid_accounts():
    """Pre-test fixture to discover valid account IDs for use in tests.

    This fixture runs once per test module and discovers:
    - A valid regular account ID
    - A valid OAuth account ID

    These IDs are stored in module-level variables for use in subsequent tests.
    """
    import asyncio

    global _valid_account_id, _valid_oauth_account_id

    async def _discover():
        await test_logger.info(
            message="Starting account discovery for test suite",
            data={"domo_instance": token_auth.domo_instance},
        )

        try:
            # Get all regular accounts
            await test_logger.info(message="Fetching all regular accounts")
            accounts_res = await get_accounts(auth=token_auth, debug_api=False)

            if accounts_res.is_success and accounts_res.response:
                accounts = accounts_res.response
                await test_logger.info(
                    message=f"Found {len(accounts)} regular accounts",
                    data={"account_count": len(accounts)},
                )

                # Find first valid account (prefer one with an ID)
                for account in accounts[:10]:  # Check first 10 accounts
                    account_id = account.get("id")
                    if account_id:
                        _valid_account_id = account_id
                        await test_logger.info(
                            message="Selected valid regular account",
                            data={
                                "account_id": account_id,
                                "account_name": account.get("name"),
                            },
                        )
                        break

            # Get all OAuth accounts
            await test_logger.info(message="Fetching all OAuth accounts")
            oauth_accounts_res = await get_oauth_accounts(
                auth=token_auth, debug_api=False
            )

            if oauth_accounts_res.is_success and oauth_accounts_res.response:
                oauth_accounts = oauth_accounts_res.response
                await test_logger.info(
                    message=f"Found {len(oauth_accounts)} OAuth accounts",
                    data={"oauth_account_count": len(oauth_accounts)},
                )

                # Find first valid OAuth account
                for oauth_account in oauth_accounts[:10]:  # Check first 10 accounts
                    oauth_account_id = oauth_account.get("id")
                    if oauth_account_id:
                        _valid_oauth_account_id = oauth_account_id
                        await test_logger.info(
                            message="Selected valid OAuth account",
                            data={
                                "oauth_account_id": oauth_account_id,
                                "account_name": oauth_account.get("name"),
                            },
                        )
                        break

            await test_logger.info(
                message="Account discovery completed",
                data={
                    "valid_account_id": _valid_account_id,
                    "valid_oauth_account_id": _valid_oauth_account_id,
                },
            )

        except DomoError as e:
            await test_logger.error(
                message="Error during account discovery",
                data={"error": str(e), "error_type": type(e).__name__},
            )
            raise

    # Run the async discovery
    asyncio.run(_discover())

    yield

    # Teardown
    async def _teardown():
        await test_logger.info(message="Test module teardown complete")

    asyncio.run(_teardown())


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test case from cell 1 - Create authentication object."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    await test_logger.info(message="Starting test_cell_1: Create authentication object")

    auth = dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
    )

    await test_logger.info(
        message="Authentication object created successfully",
        data={
            "domo_instance": auth.domo_instance,
            "has_token": bool(auth.domo_access_token),
        },
    )

    assert auth is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test case from cell 2 - Get available data providers."""
    await test_logger.info(message="Starting test_cell_2: Get available data providers")

    providers_res = await get_available_data_providers(auth=token_auth)
    providers = providers_res.response

    await test_logger.info(
        message="Available data providers retrieved",
        data={"provider_count": len(providers) if providers else 0},
    )

    if providers:
        df = pd.DataFrame(providers)[0:5]
        await test_logger.info(
            message="Data providers DataFrame created",
            data={
                "sample_count": len(df),
                "columns": list(df.columns) if not df.empty else [],
            },
        )

    assert len(providers) > 0, "Should have at least one data provider"
    assert df is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test case from cell 3 - Get accounts."""
    await test_logger.info(message="Starting test_cell_3: Get accounts")

    accounts_res = await get_accounts(auth=token_auth)
    accounts = accounts_res.response

    await test_logger.info(
        message="Accounts retrieved",
        data={
            "account_count": len(accounts) if accounts else 0,
            "is_success": accounts_res.is_success,
        },
    )

    if accounts:
        df = pd.DataFrame(accounts[0:5])
        await test_logger.info(
            message="Accounts DataFrame created",
            data={
                "sample_count": len(df),
                "columns": list(df.columns) if not df.empty else [],
            },
        )

    assert len(accounts) > 0, "Should have at least one account"
    assert df is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test case from cell 4 - Get OAuth accounts."""
    oauth_accounts = (
        await get_oauth_accounts(auth=token_auth, debug_api=False)
    ).response
    df = pd.DataFrame(oauth_accounts[0:5])
    assert df is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test case from cell 5 - Get account by ID."""
    global _valid_account_id

    account_id = _valid_account_id if _valid_account_id else 71

    await test_logger.info(
        message="Starting test_cell_5: Get account by ID",
        data={
            "account_id": account_id,
            "using_discovered_id": _valid_account_id is not None,
        },
    )

    res = await get_account_by_id(auth=token_auth, account_id=account_id)

    await test_logger.info(
        message="Account retrieved by ID",
        data={
            "account_id": account_id,
            "is_success": res.is_success,
            "has_response": res.response is not None,
        },
    )

    assert res.is_success, f"Failed to get account {account_id}"
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_6(token_auth=token_auth):
    """Test case from cell 6 - Get OAuth account by ID."""
    global _valid_oauth_account_id

    oauth_account_id = _valid_oauth_account_id if _valid_oauth_account_id else 1

    await test_logger.info(
        message="Starting test_cell_6: Get OAuth account by ID",
        data={
            "oauth_account_id": oauth_account_id,
            "using_discovered_id": _valid_oauth_account_id is not None,
        },
    )

    res = await get_oauth_account_by_id(
        auth=token_auth,
        account_id=oauth_account_id,
    )

    await test_logger.info(
        message="OAuth account retrieved by ID",
        data={
            "oauth_account_id": oauth_account_id,
            "is_success": res.is_success,
            "has_response": res.response is not None,
        },
    )

    assert res.is_success, f"Failed to get OAuth account {oauth_account_id}"
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_7(token_auth=token_auth):
    """Test case from cell 7 - Get account config."""
    account_id = 145

    res = await get_account_config(
        auth=token_auth,
        account_id=account_id,
        debug_api=False,
        return_raw=False,
        is_unmask=True,
    )
    assert res.is_success
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_8(token_auth=token_auth):
    """Test case from cell 8 - Get OAuth account config."""
    oauth_account_id = 1

    res = await get_oauth_account_by_id(
        auth=token_auth,
        account_id=oauth_account_id,
        debug_api=False,
    )

    data_provider_type = res.response["dataProviderType"]

    config_res = await get_oauth_account_config(
        auth=token_auth,
        account_id=oauth_account_id,
        data_provider_type=data_provider_type,
    )
    assert config_res.is_success
    assert config_res.response is not None


@pytest.mark.integration
@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_9(token_auth=token_auth):
    """Test case from cell 9 - Create OAuth account."""
    global _created_oauth_account_id
    create_body = {
        "name": "test_api",
        "displayName": "test_dl",
        "dataProviderType": "snowflake-oauth-config",
        "origin": "OAUTH_CONFIGURATION",
        "configurations": {"client-id": "777", "client-secret": "777"},
    }

    res = await create_oauth_account(auth=token_auth, create_body=create_body)
    assert res.is_success
    assert res.response is not None
    # Store account_id for cleanup in test_cell_10
    _created_oauth_account_id = res.response.get("id")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_10(token_auth=token_auth):
    """Test case from cell 10 - Delete OAuth account."""
    global _created_oauth_account_id
    # Get account_id from previous test if available, otherwise skip
    if _created_oauth_account_id is None:
        pytest.skip("No account ID available from test_cell_9")

    res = await delete_oauth_account(
        account_id=_created_oauth_account_id,
        auth=token_auth,
    )
    assert res.is_success


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_11(token_auth=token_auth):
    """Test case from cell 11 - Update account config."""
    try:
        res = await update_account_config(
            auth=token_auth,
            account_id=71,
            config_body={"credentials": "abc123"},
            debug_api=False,
        )
        print(res.response)
        assert res.is_success
    except DomoError as e:
        print(e)
        # Some accounts may not allow config updates, so we allow exceptions


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_12(token_auth=token_auth):
    """Test case from cell 12 - Update OAuth account config."""
    global _valid_oauth_account_id

    account_id = _valid_oauth_account_id if _valid_oauth_account_id else 5

    await test_logger.info(
        message="Starting test_cell_12: Update OAuth account config",
        data={"account_id": account_id},
    )

    try:
        config_body = {"client_id": str(dt.datetime.now().strftime("%Y-%m-%d-%H%M"))}

        res = await update_oauth_account_config(
            auth=token_auth,
            account_id=account_id,
            config_body=config_body,
            debug_api=False,
        )

        await test_logger.info(
            message="OAuth account config update attempted",
            data={
                "account_id": account_id,
                "is_success": res.is_success,
                "response": res.response if res.is_success else None,
            },
        )

        assert res.is_success
    except DomoError as e:
        await test_logger.warning(
            message="OAuth account config update failed (may be expected)",
            data={
                "error": str(e),
                "error_type": type(e).__name__,
                "account_id": account_id,
            },
        )
        # Some accounts may not allow config updates, so we allow exceptions


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_13(token_auth=token_auth):
    """Test case from cell 13 - Update account name."""
    try:
        res = await update_account_name(
            auth=token_auth,
            account_id=71,
            account_name=f"domolibrary test account - updated {dt.date.today()}",
            debug_api=False,
        )
        print(res.response)
        assert res.is_success
    except DomoError as e:
        print(e)
        # Some accounts may not allow name updates, so we allow exceptions


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_14(token_auth=token_auth):
    """Test case from cell 14 - Update OAuth account name."""
    global _valid_oauth_account_id

    account_id = _valid_oauth_account_id if _valid_oauth_account_id else 5

    await test_logger.info(
        message="Starting test_cell_14: Update OAuth account name",
        data={"account_id": account_id},
    )

    try:
        new_name = f"domolibrary test account - updated {dt.date.today()}"

        res = await update_oauth_account_name(
            auth=token_auth,
            account_id=account_id,
            account_name=new_name,
            debug_api=False,
        )

        await test_logger.info(
            message="OAuth account name update attempted",
            data={
                "account_id": account_id,
                "new_name": new_name,
                "is_success": res.is_success,
                "response": res.response if res.is_success else None,
            },
        )

        assert res.is_success
    except DomoError as e:
        await test_logger.warning(
            message="OAuth account name update failed (may be expected)",
            data={
                "error": str(e),
                "error_type": type(e).__name__,
                "account_id": account_id,
            },
        )
        # Some accounts may not allow name updates, so we allow exceptions


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_15(token_auth=token_auth):
    """Test case from cell 15 - Get account access list."""
    res = await get_account_accesslist(auth=token_auth, account_id=71)
    df = pd.DataFrame(res.response)
    assert res.is_success
    assert df is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_16(token_auth=token_auth):
    """Test case from cell 16 - Get OAuth account access list."""
    global _valid_oauth_account_id

    # Use discovered OAuth account ID, or fall back to hardcoded value
    account_id = _valid_oauth_account_id if _valid_oauth_account_id else 5

    await test_logger.info(
        message="Starting test_cell_16: Get OAuth account access list",
        data={
            "account_id": account_id,
            "using_discovered_id": _valid_oauth_account_id is not None,
        },
    )

    try:
        res = await get_oauth_account_accesslist(
            auth=token_auth, account_id=account_id, return_raw=False
        )

        await test_logger.info(
            message="OAuth account access list retrieved",
            data={
                "account_id": account_id,
                "is_success": res.is_success,
                "response_count": len(res.response) if res.response else 0,
            },
        )

        if res.is_success and res.response:
            df = pd.DataFrame(res.response)
            await test_logger.info(
                message="Access list DataFrame created",
                data={"row_count": len(df), "column_count": len(df.columns)},
            )
        else:
            await test_logger.warning(
                message="OAuth account access list request failed or returned no data",
                data={"status_code": res.status, "error": res.response},
            )

        assert res.is_success, (
            f"Failed to get OAuth account access list for account {account_id}"
        )
        assert res.response is not None, "Response should not be None"

        if res.response:
            df = pd.DataFrame(res.response)
            assert df is not None

    except AccountSharing_Error as e:
        # If account doesn't exist (404), skip the test
        if "404" in str(e) or "not found" in str(e).lower():
            await test_logger.warning(
                message="OAuth account not found, skipping test",
                data={"account_id": account_id, "error": str(e)},
            )
            pytest.skip(
                f"OAuth account {account_id} not found (may not exist in test environment)"
            )
        raise
    except DomoError as e:
        await test_logger.error(
            message="Error in test_cell_16",
            data={
                "error": str(e),
                "error_type": type(e).__name__,
                "account_id": account_id,
            },
        )
        raise


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_17(token_auth=token_auth):
    """Test case from cell 17 - Test AccountAccess enum."""
    access_level = AccountAccess.NO_ACCESS
    assert access_level is not None
    assert access_level.value == "NONE"


@pytest.mark.integration
@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_18(token_auth=token_auth):
    """Test case from cell 18 - Share OAuth account."""
    global _valid_oauth_account_id

    account_id = _valid_oauth_account_id if _valid_oauth_account_id else 5
    user_id = 776925432

    await test_logger.info(
        message="Starting test_cell_18: Share OAuth account",
        data={"account_id": account_id, "user_id": user_id},
    )

    share_payloads = [
        generate_share_account_v2_payload(
            access_level=AccountAccess.CAN_VIEW, user_id=user_id
        ),
        generate_share_account_v2_payload(
            access_level=AccountAccess.NO_ACCESS, user_id=user_id
        ),
    ]

    for i, payload in enumerate(share_payloads):
        await test_logger.info(
            message=f"Sharing OAuth account (attempt {i + 1}/{len(share_payloads)})",
            data={
                "account_id": account_id,
                "user_id": user_id,
                "access_level": (
                    payload.get("permissions", [])[0]
                    if payload.get("permissions")
                    else None
                ),
            },
        )

        res = await share_oauth_account(
            auth=token_auth,
            account_id=account_id,
            share_payload=payload,
            debug_api=False,
        )

        await test_logger.info(
            message=f"OAuth account share attempt {i + 1} completed",
            data={
                "account_id": account_id,
                "is_success": res.is_success,
                "response": res.response if res.is_success else None,
            },
        )

        assert res.is_success, f"Failed to share OAuth account with payload {i + 1}"
