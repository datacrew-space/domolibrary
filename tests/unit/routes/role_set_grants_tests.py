"""`set_role_grants` replaces; `is_replace=False` must fail loudly.

`DomoRole.set_grants` advertises `is_replace`, but the route had no such
parameter — it landed in `**context_kwargs` and was dropped without a warning
(client/context.py keeps a key only `if hasattr(context, key)`, and RouteContext
has no such field). So `is_replace=False` silently REPLACED, the exact opposite
of what was asked.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import role as role_routes

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)


def _fake(calls):
    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(status=200, response={}, is_success=True)

    return fake


@pytest.mark.asyncio
async def test_set_role_grants_puts_the_bare_list(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    await role_routes.set_role_grants(auth=token_auth, role_id="r1", grants=["a", "b"])

    assert calls[0]["method"] == "PUT"
    assert calls[0]["url"].endswith("/roles/r1/authorities")
    assert calls[0]["body"] == ["a", "b"]


@pytest.mark.asyncio
async def test_is_replace_false_raises_instead_of_silently_replacing(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    with pytest.raises(ValueError, match="cannot merge"):
        await role_routes.set_role_grants(
            auth=token_auth, role_id="r1", grants=["a"], is_replace=False
        )

    assert calls == [], "the request must not be sent when it cannot be honoured"


@pytest.mark.asyncio
async def test_is_replace_true_is_the_default_and_proceeds(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    await role_routes.set_role_grants(
        auth=token_auth, role_id="r1", grants=["a"], is_replace=True
    )

    assert len(calls) == 1
