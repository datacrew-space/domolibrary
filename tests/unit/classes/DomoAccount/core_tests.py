r"""
Test file for DomoAccount class and DomoAccounts manager.
Tests account retrieval and manager operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoAccount.core import DomoAccount, DomoAccounts
from domolibrary.client.context import RouteContext

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_ACCOUNT_ID = os.environ.get("ACCOUNT_ID_1")


@pytest.mark.asyncio
async def test_account_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of account by ID."""
    if not TEST_ACCOUNT_ID:
        pytest.skip("ACCOUNT_ID_1 not set in environment")

    account = await DomoAccount.get_by_id(
        auth=token_auth,
        account_id=int(TEST_ACCOUNT_ID)
        if TEST_ACCOUNT_ID.isdigit()
        else TEST_ACCOUNT_ID,
    )

    assert account is not None
    assert isinstance(account, DomoAccount)
    assert account.auth.domo_instance == token_auth.domo_instance


@pytest.mark.asyncio
async def test_account_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_ACCOUNT_ID:
        pytest.skip("ACCOUNT_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    account = await DomoAccount.get_by_id(
        auth=token_auth,
        account_id=int(TEST_ACCOUNT_ID)
        if TEST_ACCOUNT_ID.isdigit()
        else TEST_ACCOUNT_ID,
        context=context,
    )

    assert account is not None


@pytest.mark.asyncio
async def test_account_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_ACCOUNT_ID:
        pytest.skip("ACCOUNT_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    account1 = await DomoAccount.get_by_id(
        auth=token_auth,
        account_id=int(TEST_ACCOUNT_ID)
        if TEST_ACCOUNT_ID.isdigit()
        else TEST_ACCOUNT_ID,
        context=context1,
    )

    account2 = await DomoAccount.get_by_id(
        auth=token_auth,
        account_id=int(TEST_ACCOUNT_ID)
        if TEST_ACCOUNT_ID.isdigit()
        else TEST_ACCOUNT_ID,
        context=context1,
    )

    assert account1.id == account2.id


@pytest.mark.asyncio
async def test_account_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    from domolibrary.routes.account.exceptions import AccountNoMatchError

    with pytest.raises(AccountNoMatchError):
        await DomoAccount.get_by_id(
            auth=token_auth,
            account_id=999999999,
        )


@pytest.mark.asyncio
async def test_accounts_manager_get(token_auth=token_auth):
    """Test DomoAccounts.get() retrieves list of accounts."""
    accounts_manager = DomoAccounts(auth=token_auth)
    accounts = await accounts_manager.get(maximum=5)

    assert accounts is not None
    assert isinstance(accounts, list)
    # Note: maximum parameter doesn't guarantee limit, just requests that many
    # So we check that we got some accounts back

    if len(accounts) > 0:
        # Accounts can be DomoAccount, DomoAccountCredential, or DomoAccount_OAuth
        # All inherit from DomoAccount_Default
        from domolibrary.classes.DomoAccount.account_default import DomoAccount_Default

        assert isinstance(accounts[0], DomoAccount_Default)
