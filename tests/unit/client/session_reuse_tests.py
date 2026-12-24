"""Behavior tests for the decoupled session architecture.

Two orthogonal axes:
  - reuse_session (default on): pool one httpx session per auth.
  - cache_responses (default off): response caching transport.

Plus lifecycle: auth.close_session() / async context manager teardown, and
event-loop-binding detection (a cached session bound to another loop is not
reused). Tested through public interfaces; the HTTP boundary is mocked so no
network is required.
"""

import asyncio

import httpx
import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.cached_transport import CachedAsyncHTTPTransport
from domolibrary.client.context import RouteContext
from domolibrary.client.get_data import _create_httpx_session, _is_session_usable


def _mock_client() -> httpx.AsyncClient:
    """An AsyncClient whose transport returns a canned 200 (no network)."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        client._crew_event_loop = asyncio.get_running_loop()
    except RuntimeError:
        client._crew_event_loop = None
    return client


def _auth() -> dmda_token.DomoTokenAuth:
    return dmda_token.DomoTokenAuth(domo_access_token="tok", domo_instance="test")


# --- axis defaults --------------------------------------------------------


@pytest.mark.unit
def test_defaults_reuse_on_cache_off():
    """Connection reuse is on by default; response caching is opt-in."""
    ctx = RouteContext()
    assert ctx.reuse_session is True
    assert ctx.cache_responses is False


@pytest.mark.unit
def test_auth_response_cache_off_by_default():
    assert _auth().cache_responses is False


# --- cache_responses controls the transport (independent of reuse) --------


@pytest.mark.unit
def test_cache_responses_false_uses_plain_transport():
    session, _ = _create_httpx_session(None, cache_responses=False)
    assert not isinstance(session._transport, CachedAsyncHTTPTransport)


@pytest.mark.unit
def test_cache_responses_true_uses_caching_transport():
    session, _ = _create_httpx_session(None, cache_responses=True)
    assert isinstance(session._transport, CachedAsyncHTTPTransport)


# --- _is_session_usable ---------------------------------------------------


@pytest.mark.unit
async def test_session_usable_none_and_current_loop():
    assert _is_session_usable(None) is False
    assert _is_session_usable(_mock_client()) is True  # open, on the running loop


@pytest.mark.unit
async def test_session_unusable_when_closed():
    client = _mock_client()
    await client.aclose()
    assert _is_session_usable(client) is False


@pytest.mark.unit
async def test_session_unusable_when_bound_to_other_loop():
    """A session tagged with a different (closed) loop must not be reused."""
    client = _mock_client()
    other_loop = asyncio.new_event_loop()
    other_loop.close()
    client._crew_event_loop = other_loop  # not the running loop
    assert _is_session_usable(client) is False


# --- reuse_session: pool one session per auth -----------------------------


@pytest.mark.unit
async def test_reuse_session_pools_one_session_per_auth(monkeypatch):
    """Two calls on one auth reuse a single pooled session (bulk-update win)."""
    monkeypatch.setattr(
        gd,
        "_create_httpx_session",
        lambda session, **kw: (session or _mock_client(), session is None),
    )
    auth = _auth()
    await gd.get_data(url="https://test.domo.com/api/x", method="GET", auth=auth)
    pooled = auth._cached_session
    assert pooled is not None

    await gd.get_data(url="https://test.domo.com/api/y", method="GET", auth=auth)
    assert auth._cached_session is pooled  # reused, not recreated
    await auth.close_session()


@pytest.mark.unit
async def test_reuse_session_off_does_not_pool(monkeypatch):
    monkeypatch.setattr(
        gd,
        "_create_httpx_session",
        lambda session, **kw: (session or _mock_client(), session is None),
    )
    auth = _auth()
    ctx = RouteContext(reuse_session=False)
    await gd.get_data(
        url="https://test.domo.com/api/x", method="GET", auth=auth, context=ctx
    )
    assert auth._cached_session is None  # nothing cached on auth


# --- lifecycle: teardown --------------------------------------------------


@pytest.mark.unit
async def test_close_session_tears_down_pool():
    auth = _auth()
    auth._cached_session = _mock_client()
    await auth.close_session()
    assert auth._cached_session is None


@pytest.mark.unit
async def test_auth_async_context_manager_closes_session():
    auth = _auth()
    async with auth as a:
        a._cached_session = _mock_client()
        session = a._cached_session
    assert auth._cached_session is None
    assert session.is_closed is True
