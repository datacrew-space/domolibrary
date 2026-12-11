"""Offline tests for design access reads/writes in routes/enterprise_apps.

Behaviour pinned here was established live against sandbox-instance on
2026-08-31:

  * `parts="owners"` IS a design's access list; `GET /permissions/{LEVEL}` 405s.
  * `POST /permissions/ADMIN` is ADDITIVE, not a replace.
  * the `role` on each entry is the principal's INSTANCE role, not a
    design-level tier.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import enterprise_apps as ea

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)

# Shaped like a real response: `role` is the user's instance role.
_OWNERS = [
    {"id": 111, "displayName": "Owner One", "role": "Admin", "roleId": 1},
    {"id": 222, "displayName": "Owner Two", "role": "Editor", "roleId": 3},
]


def _fake(calls: list, *, response=None, is_success=True, status=200):
    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(
            status=status,
            response=response if response is not None else {},
            is_success=is_success,
        )

    return fake


# --- get_design_owners -------------------------------------------------------


@pytest.mark.asyncio
async def test_get_design_owners_requests_the_owners_part(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={"owners": _OWNERS}))

    res = await ea.get_design_owners(design_id="d1", auth=token_auth)

    assert calls[0]["method"].upper() == "GET"
    assert calls[0]["params"]["parts"] == "owners"
    assert res.response == _OWNERS


@pytest.mark.asyncio
async def test_get_design_permissions_is_a_deprecated_alias(monkeypatch):
    """Public name — must keep working, and must say it is going away."""
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={"owners": _OWNERS}))

    with pytest.deprecated_call():
        res = await ea.get_design_permissions(design_id="d1", auth=token_auth)

    assert res.response == _OWNERS
    assert calls[0]["params"]["parts"] == "owners"


# --- add_design_admin --------------------------------------------------------


@pytest.mark.asyncio
async def test_add_design_admin_preserves_existing_principals(monkeypatch):
    """The union is posted, so an add never drops someone already on the list."""
    calls: list = []

    async def fake(**kwargs):
        calls.append(kwargs)
        if str(kwargs.get("method", "")).upper() == "GET":
            return ResponseGetData(
                status=200, response={"owners": _OWNERS}, is_success=True
            )
        return ResponseGetData(status=200, response={}, is_success=True)

    monkeypatch.setattr(gd, "get_data", fake)

    await ea.add_design_admin(design_id="d1", auth=token_auth, user_ids=[333])

    post = next(c for c in calls if str(c.get("method", "")).upper() == "POST")
    assert post["url"].endswith("/designs/d1/permissions/ADMIN")
    assert post["body"] == [111, 222, 333]


@pytest.mark.asyncio
async def test_add_design_admin_normalises_string_ids(monkeypatch):
    """A str id used to survive `set()` alongside its int twin and be posted
    twice; ids are coerced and sorted so the body is deterministic."""
    calls: list = []

    async def fake(**kwargs):
        calls.append(kwargs)
        if str(kwargs.get("method", "")).upper() == "GET":
            return ResponseGetData(
                status=200, response={"owners": _OWNERS}, is_success=True
            )
        return ResponseGetData(status=200, response={}, is_success=True)

    monkeypatch.setattr(gd, "get_data", fake)

    await ea.add_design_admin(design_id="d1", auth=token_auth, user_ids=["222", "333"])

    post = next(c for c in calls if str(c.get("method", "")).upper() == "POST")
    assert post["body"] == [111, 222, 333], "duplicate or unsorted ids in body"


@pytest.mark.asyncio
async def test_add_design_admin_accepts_a_bare_id(monkeypatch):
    calls: list = []

    async def fake(**kwargs):
        calls.append(kwargs)
        if str(kwargs.get("method", "")).upper() == "GET":
            return ResponseGetData(
                status=200, response={"owners": _OWNERS}, is_success=True
            )
        return ResponseGetData(status=200, response={}, is_success=True)

    monkeypatch.setattr(gd, "get_data", fake)

    await ea.add_design_admin(design_id="d1", auth=token_auth, user_ids=444)

    post = next(c for c in calls if str(c.get("method", "")).upper() == "POST")
    assert post["body"] == [111, 222, 444]
