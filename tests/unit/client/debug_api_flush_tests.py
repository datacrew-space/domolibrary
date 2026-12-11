"""``debug_api=True`` output reaches the console in a short script (issue #1810).

``cl`` buffers records (batch of 100, 30 s flush). A script that ends right
after one route call never reaches either trigger, so the documented recipe
printed nothing. The documented ``async with`` auth pattern now flushes on exit,
and ``flush_logs()`` is the public call for scripts that do not use it.

Every ``httpx`` client is a ``MockTransport`` and sockets are blocked, so no
test here can reach a network.
"""

import socket

import httpx
import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.utils.logging.colored_logger import flush_logs, set_domolibrary_logger

FAKE_TOKEN = "tok-FAKE-1810-do-not-log"
MARKER = "debug_api request: GET https://test.domo.com/api/flush-1810"


@pytest.fixture(autouse=True)
def _no_sockets(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("test attempted a real socket connection")

    # Not ``socket.connect``: the Windows event loop connects a loopback socketpair.
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.fixture
def debug_logging():
    """The documented recipe: ``set_domolibrary_logger(min_level="DEBUG")``."""
    base = gd.logger._logger
    original_level = gd.logger.get_level()
    handler_levels = [
        (h, getattr(h, "log_level", None)) for h in getattr(base, "handlers", [])
    ]
    set_domolibrary_logger(min_level="DEBUG")
    yield
    gd.logger.set_level(original_level)
    for handler, level in handler_levels:
        if level is not None:
            handler.log_level = level


def _auth() -> dmda_token.DomoTokenAuth:
    return dmda_token.DomoTokenAuth(domo_instance="test", domo_access_token=FAKE_TOKEN)


async def _one_debug_call(auth: dmda_token.DomoTokenAuth) -> None:
    session = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={}))
    )
    res = await gd.get_data(
        url="https://test.domo.com/api/flush-1810",
        method="GET",
        auth=auth,
        session=session,
        debug_api=True,
    )
    assert res.is_success


@pytest.mark.unit
async def test_debug_api_line_is_buffered_until_flushed(debug_logging, capsys):
    """Pins the cause: without a flush the line is not on the console yet."""
    await _one_debug_call(_auth())

    assert MARKER not in capsys.readouterr().out
    await flush_logs()


@pytest.mark.unit
async def test_flush_logs_prints_debug_api_request(debug_logging, capsys):
    await _one_debug_call(_auth())
    await flush_logs()

    assert MARKER in capsys.readouterr().out


@pytest.mark.unit
async def test_async_with_auth_exit_prints_debug_api_request(debug_logging, capsys):
    async with _auth() as auth:
        await _one_debug_call(auth)

    out = capsys.readouterr().out
    assert MARKER in out
    assert FAKE_TOKEN not in out


@pytest.fixture
def failing_flush(monkeypatch):
    async def boom():
        raise OSError("flush-1810-broken-sink")

    # Patched where it is looked up: auth.base imported the name.
    monkeypatch.setattr("domolibrary.auth.base.flush_logs", boom)


@pytest.mark.unit
async def test_flush_failure_does_not_mask_body_exception(failing_flush, capsys):
    with pytest.raises(ValueError, match="user-error-1810"):
        async with _auth():
            raise ValueError("user-error-1810")

    err = capsys.readouterr().err
    assert "flush_logs failed" in err
    assert "OSError: flush-1810-broken-sink" in err


@pytest.mark.unit
async def test_flush_failure_propagates_on_clean_exit(failing_flush):
    with pytest.raises(OSError, match="flush-1810-broken-sink"):
        async with _auth():
            pass


@pytest.mark.unit
async def test_clean_exit_with_working_flush_raises_nothing(debug_logging):
    async with _auth():
        pass
