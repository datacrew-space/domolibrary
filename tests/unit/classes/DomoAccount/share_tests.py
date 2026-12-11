"""`DomoAccount.share()` / `DomoAccount_OAuth.share()` could not execute at all.

Both imported a name that does not exist in `routes.account` (`AccessLevel` /
`ShareAccount_AccessLevel` — the enum is `AccountAccess`) and then called
`.generate_payload()`, which is defined nowhere in the library. Every call
raised ImportError or AttributeError before reaching the network.

They now use the real builders in routes/account/access.py. Verified live on
sandbox-instance 2026-08-31: sharing a throwaway account with
`AccountAccess.CAN_VIEW` landed as CAN_VIEW — the requested level, not a
widened one.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoAccount.account_default import DomoAccount_Default
from domolibrary.classes.DomoAccount.account_oauth import DomoAccount_OAuth
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.account import access as account_routes_access
from domolibrary.routes.account.access import AccountAccess, AccountAccess_v1

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)


def _account():
    return DomoAccount_Default(
        auth=token_auth, id="123", raw={}, name="a", data_provider_type="abstract"
    )


def _oauth_account():
    return DomoAccount_OAuth(
        auth=token_auth, id="123", raw={}, name="a", data_provider_type="abstract"
    )


def _capture(monkeypatch, target):
    calls: list = []

    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(status=200, response={}, is_success=True)

    monkeypatch.setattr(account_routes_access, target, fake)
    return calls


# --- the names the broken code referenced simply are not there ---------------


def test_the_symbols_the_old_code_imported_do_not_exist():
    assert not hasattr(account_routes_access, "AccessLevel")
    assert not hasattr(account_routes_access, "ShareAccount_AccessLevel")
    assert not hasattr(AccountAccess.CAN_VIEW, "generate_payload")


# --- DomoAccount.share -------------------------------------------------------


@pytest.mark.asyncio
async def test_share_builds_a_v2_user_payload(monkeypatch):
    calls = _capture(monkeypatch, "share_account")

    await _account().share(user_id=456, access_level=AccountAccess.CAN_EDIT)

    assert calls[0]["share_payload"] == {
        "type": "USER",
        "id": "456",
        "accessLevel": "CAN_EDIT",
    }


@pytest.mark.asyncio
async def test_share_builds_a_v2_group_payload(monkeypatch):
    calls = _capture(monkeypatch, "share_account")

    await _account().share(group_id=789, access_level=AccountAccess.CAN_VIEW)

    assert calls[0]["share_payload"] == {
        "type": "GROUP",
        "id": 789,
        "accessLevel": "CAN_VIEW",
    }


@pytest.mark.asyncio
async def test_share_defaults_to_can_view_not_a_wider_level(monkeypatch):
    """The default must be the narrowest level, never an escalation."""
    calls = _capture(monkeypatch, "share_account")

    await _account().share(user_id=456)

    assert calls[0]["share_payload"]["accessLevel"] == "CAN_VIEW"


@pytest.mark.asyncio
async def test_share_accepts_a_string_access_level(monkeypatch):
    calls = _capture(monkeypatch, "share_account")

    await _account().share(user_id=456, access_level="CAN_EDIT")

    assert calls[0]["share_payload"]["accessLevel"] == "CAN_EDIT"


@pytest.mark.asyncio
async def test_share_routes_a_v1_enum_through_the_v1_builder(monkeypatch):
    calls = _capture(monkeypatch, "share_account")

    await _account().share(user_id=456, access_level=AccountAccess_v1.CAN_VIEW)

    assert calls[0]["share_payload"] == {
        "type": "USER",
        "id": 456,
        "permissions": ["READ"],
    }


@pytest.mark.asyncio
async def test_share_requires_a_principal():
    with pytest.raises(ValueError):
        await _account().share()


# --- DomoAccount_OAuth.share -------------------------------------------------


@pytest.mark.asyncio
async def test_oauth_share_builds_a_v2_payload(monkeypatch):
    calls = _capture(monkeypatch, "share_oauth_account")

    await _oauth_account().share(user_id=456, access_level=AccountAccess.CAN_EDIT)

    assert calls[0]["share_payload"] == {
        "type": "USER",
        "id": "456",
        "accessLevel": "CAN_EDIT",
    }


@pytest.mark.asyncio
async def test_oauth_share_defaults_to_can_view(monkeypatch):
    calls = _capture(monkeypatch, "share_oauth_account")

    await _oauth_account().share(group_id=789)

    assert calls[0]["share_payload"]["accessLevel"] == "CAN_VIEW"


@pytest.mark.asyncio
async def test_oauth_share_requires_a_principal():
    with pytest.raises(ValueError):
        await _oauth_account().share()
