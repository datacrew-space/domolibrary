"""Offline tests pinning `create_user`'s v3 `sendNotification` query param.

The gotcha this guards (DUG Slack 2026-09-08, cited in
`routes/user/core.py::create_user`): the v3 Users API takes
`sendNotification` as a **query param**, and silently ignores the v1
API's `sendInvite`. A regression that moved the flag into the body, or
renamed it, would send invite emails with no error and no failing test --
which is why the assertions below are on `params`, by exact key, rather
than on "the call happened".
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.user import core as user_core

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)

_CREATED = {"id": 7502672987, "displayName": "Test User"}


def _fake(calls: list):
    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(status=200, response=_CREATED, is_success=True)

    return fake


async def _create(calls, **kwargs):
    return await user_core.create_user(
        auth=token_auth,
        display_name="Test User",
        email_address="test@example.com",
        role_id=2,
        **kwargs,
    )


@pytest.mark.asyncio
async def test_default_sends_the_invite_email(monkeypatch):
    """Additive kwarg -- the default must preserve pre-PR behaviour."""
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    await _create(calls)

    assert calls[0]["params"] == {"sendNotification": True}


@pytest.mark.asyncio
async def test_false_suppresses_the_invite_email(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    await _create(calls, send_notification=False)

    assert calls[0]["params"] == {"sendNotification": False}


@pytest.mark.asyncio
async def test_flag_travels_as_a_query_param_not_in_the_body(monkeypatch):
    """The whole point of the v1-vs-v3 gotcha: body placement is ignored."""
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls))

    await _create(calls, send_notification=False)

    body = calls[0]["body"]
    assert "sendNotification" not in body
    assert "sendInvite" not in body
    assert calls[0]["url"].endswith("/api/content/v3/users")
