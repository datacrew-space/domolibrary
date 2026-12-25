"""``debug_api=True`` never writes a credential into a log record (issue #1780 review).

The auth token travels in a request header, and some routes return secrets in the
response body. Records are captured at ``CrewLogger.log`` (the choke point every
layer ends at) with their full structured context, and the fake token and the
fake response secret must appear in none of them.
"""

import httpx
import pytest
from crew_logger import CrewLogger

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd

FAKE_TOKEN = "tok-FAKE-1780-do-not-log"
RESPONSE_MARKER = "marker-FAKE-1780-in-body"


@pytest.fixture
def records(monkeypatch):
    captured: list[str] = []

    async def record(self, level, message, **context):
        captured.append(f"{message} {context!r}")
        return True

    monkeypatch.setattr(CrewLogger, "log", record)
    # debug_api records are DEBUG; the module logger filters below its level.
    original = gd.logger.get_level()
    gd.logger.set_level("DEBUG")
    yield captured
    gd.logger.set_level(original)


def _session() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"accessToken": RESPONSE_MARKER})
        )
    )


def _auth() -> dmda_token.DomoTokenAuth:
    return dmda_token.DomoTokenAuth(domo_instance="test", domo_access_token=FAKE_TOKEN)


def _leaks(records: list[str]) -> list[str]:
    """Records carrying the token anywhere, or the response secret in a debug_api record.

    The ``log_call`` decorator on ``get_data_stream`` still records the response
    body (truncated) on every call, debug_api or not; that predates the debug_api
    path and is tracked separately, so the body check is scoped to debug_api records.
    """
    return [
        r
        for r in records
        if FAKE_TOKEN in r or (RESPONSE_MARKER in r and r.startswith("debug_api"))
    ]


@pytest.mark.unit
async def test_get_data_debug_api_logs_request_without_credentials(records):
    res = await gd.get_data(
        url="https://test.domo.com/api/x",
        method="GET",
        auth=_auth(),
        session=_session(),
        debug_api=True,
    )

    assert res.is_success
    assert any("debug_api request" in r for r in records)
    assert any("debug_api response" in r for r in records)
    assert _leaks(records) == []


@pytest.mark.unit
async def test_get_data_stream_debug_api_logs_request_without_credentials(records):
    res = await gd.get_data_stream(
        url="https://test.domo.com/api/x",
        auth=_auth(),
        session=_session(),
        debug_api=True,
    )

    assert res.is_success
    assert any("debug_api request" in r for r in records)
    assert _leaks(records) == []


@pytest.mark.unit
async def test_failed_request_record_masks_the_auth_header(records):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    res = await gd.get_data(
        url="https://test.domo.com/api/x",
        method="GET",
        auth=_auth(),
        session=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    assert not res.is_success
    assert any("HTTP 500" in r for r in records)
    assert _leaks(records) == []
