"""Which errors ``run_with_retry`` retries when none are named."""

import httpx
import pytest

from domolibrary.base.exceptions import DomoError
from domolibrary.utils import chunk_execution as dmce


def _counting(error):
    calls = []

    @dmce.run_with_retry(max_retry=1)
    async def fn():
        calls.append(1)
        raise error

    return fn, calls


@pytest.mark.parametrize(
    "error", [DomoError(message="boom"), httpx.ReadError("reset")], ids=type
)
async def test_domo_and_http_errors_are_retried(error):
    fn, calls = _counting(error)
    with pytest.raises(type(error)):
        await fn()
    assert len(calls) == 2


async def test_unknown_error_is_not_retried():
    fn, calls = _counting(RuntimeError("a bug"))
    with pytest.raises(RuntimeError):
        await fn()
    assert len(calls) == 1
