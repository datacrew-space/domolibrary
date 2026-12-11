"""Behavior tests for the default env-based auth resolver."""

import pytest

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.mcp_server.resolvers import env_auth_resolver


async def test_env_resolver_builds_token_auth_from_env(monkeypatch):
    monkeypatch.setenv("DOMO_INSTANCE", "acme")
    monkeypatch.setenv("DOMO_ACCESS_TOKEN", "tok-123")

    auth = await env_auth_resolver("ignored-in-standalone")

    assert isinstance(auth, DomoTokenAuth)
    assert auth.domo_instance == "acme"
    assert auth.domo_access_token == "tok-123"


async def test_env_resolver_raises_loudly_when_env_missing(monkeypatch):
    monkeypatch.delenv("DOMO_INSTANCE", raising=False)
    monkeypatch.delenv("DOMO_ACCESS_TOKEN", raising=False)

    with pytest.raises(RuntimeError):
        await env_auth_resolver("acme")
