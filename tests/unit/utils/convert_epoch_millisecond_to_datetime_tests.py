"""Unit tests for `domolibrary.utils.convert.convert_epoch_millisecond_to_datetime`.

Covers the timezone-aware-UTC fix: `datetime.fromtimestamp()` without `tz=`
interprets an epoch in the *host's* local timezone and returns a naive
datetime. Domo epochs are UTC, so on any host not running `TZ=UTC` the old
behaviour silently shifted every converted timestamp by the host's offset.

`test_convert_epoch_millisecond_to_datetime_matches_regardless_of_host_tz`
is the one that actually catches a regression here: assertions against a
UTC-only test runner can't distinguish "always correct" from "correct by
accident because this host happens to run TZ=UTC" - only running under a
non-UTC `TZ` and comparing does that.
"""

from __future__ import annotations

import datetime as dt
import time

from domolibrary.utils.convert import convert_epoch_millisecond_to_datetime


def test_convert_epoch_millisecond_to_datetime_known_epoch():
    """A known epoch converts to the expected UTC instant."""
    epoch_ms = 1609459200000  # 2021-01-01T00:00:00Z

    result = convert_epoch_millisecond_to_datetime(epoch_ms)

    assert result == dt.datetime(2021, 1, 1, 0, 0, 0, tzinfo=dt.UTC)


def test_convert_epoch_millisecond_to_datetime_result_is_tz_aware():
    result = convert_epoch_millisecond_to_datetime(1609459200000)

    assert result.tzinfo is not None
    assert result.utcoffset() == dt.timedelta(0)


def test_convert_epoch_millisecond_to_datetime_none_returns_none():
    assert convert_epoch_millisecond_to_datetime(None) is None


def test_convert_epoch_millisecond_to_datetime_zero_returns_none():
    """`epoch=0` (1970-01-01T00:00:00Z) is falsy and hits the `if epoch else
    None` guard, so it returns None rather than the epoch-zero instant. This
    is the pre-existing contract, preserved as-is here - see the PR body for
    why it isn't changed as part of this fix.
    """
    assert convert_epoch_millisecond_to_datetime(0) is None


def test_convert_epoch_millisecond_to_datetime_matches_regardless_of_host_tz(
    monkeypatch,
):
    """The result must be the same UTC instant no matter the host's local TZ.

    This is the only test that can actually catch the naive-local-time
    regression: with `TZ=UTC` (the default in CI/dev), the old
    `datetime.fromtimestamp(epoch / 1000.0)` (no `tz=`) happens to produce a
    value that looks right by coincidence, since local time == UTC there.
    Forcing a non-UTC host TZ and re-running proves the fix is not relying
    on that coincidence.
    """
    epoch_ms = 1609459200000  # 2021-01-01T00:00:00Z

    monkeypatch.setenv("TZ", "America/Denver")
    time.tzset()
    try:
        result = convert_epoch_millisecond_to_datetime(epoch_ms)
    finally:
        monkeypatch.delenv("TZ", raising=False)
        time.tzset()

    assert result == dt.datetime(2021, 1, 1, 0, 0, 0, tzinfo=dt.UTC)
    assert result.utcoffset() == dt.timedelta(0)
