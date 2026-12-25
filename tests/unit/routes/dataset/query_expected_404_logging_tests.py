"""An expected 404 from the dataset query route must not log at ERROR (issue #1780).

Domo 404s ``/api/query/v1/execute/{id}`` until indexing finishes. The route turns
that into ``DatasetNotFoundError``, which callers catch, so every layer beneath it
should log the 404 below ERROR. A genuine failure (HTTP 500) must still log ERROR.
The HTTP layer is an ``httpx.MockTransport``; log records are captured at
``CrewLogger.log``, the one choke point every layer ends at.
"""

import httpx
import pytest
from crew_logger import CrewLogger
from crew_logger.client.enums import LogLevel

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes.dataset import query as dataset_query
from domolibrary.routes.dataset.exceptions import (
    DatasetNotFoundError,
    QueryRequestError,
)


@pytest.fixture
def records(monkeypatch) -> list[tuple[LogLevel, str]]:
    captured: list[tuple[LogLevel, str]] = []

    async def record(self, level, message, **context):
        captured.append((level, message))
        return True

    monkeypatch.setattr(CrewLogger, "log", record)
    return captured


def _session(status: int, text: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(status, text=text))
    )


def _auth() -> dmda_token.DomoTokenAuth:
    return dmda_token.DomoTokenAuth(domo_access_token="tok", domo_instance="test")


def _query(session: httpx.AsyncClient):
    return dataset_query.query_dataset_private(
        auth=_auth(), dataset_id="abc", sql="select 1", session=session
    )


@pytest.mark.unit
async def test_expected_404_logs_no_error_and_still_raises(records):
    with pytest.raises(DatasetNotFoundError):
        await _query(_session(404, "Not Found"))

    assert [m for lvl, m in records if lvl >= LogLevel.ERROR] == []
    assert any("404" in m or "not found" in m.lower() for _, m in records), (
        "the 404 must still be recorded, just below ERROR"
    )
    route_records = [m for _, m in records if "query_dataset_private" in m]
    assert len(route_records) == 1, route_records


@pytest.mark.unit
async def test_unexpected_500_still_logs_error(records):
    with pytest.raises(QueryRequestError):
        await _query(_session(500, "boom"))

    errors = [m for lvl, m in records if lvl == LogLevel.ERROR]
    assert any("HTTP 500" in m for m in errors)
    assert any("query_dataset_private failed" in m for m in errors)
