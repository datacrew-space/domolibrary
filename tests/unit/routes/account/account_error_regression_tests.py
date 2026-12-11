"""Regression: get_account_by_id must raise Account_GET_Error (not TypeError).

Previously the caller passed ``entity_id=`` (the signature expects
``account_id=``), so ``entity_id`` collided in ``**kwargs`` and
``RouteError.__init__`` raised ``TypeError: got multiple values for keyword
argument 'entity_id'`` — masking the real failure.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.account.core import get_account_by_id
from domolibrary.routes.account.exceptions import Account_GET_Error

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance",
    domo_access_token="fake-token",
)


@pytest.mark.asyncio
async def test_get_account_by_id_raises_account_get_error_on_failure(monkeypatch):
    async def fake_get_data(**kwargs):
        return ResponseGetData(status=500, response={"error": "boom"}, is_success=False)

    monkeypatch.setattr(gd, "get_data", fake_get_data)

    with pytest.raises(Account_GET_Error):
        await get_account_by_id(auth=token_auth, account_id="123")


def test_account_get_error_constructs_with_account_id():
    err = Account_GET_Error(account_id="123", res=None)
    assert err.entity_id == "123"
