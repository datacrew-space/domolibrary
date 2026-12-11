"""Unit tests for `domolibrary.utils.convert.convert_utc_to_timezone`.

Covers issue #1498's acceptance criteria: DST-boundary conversion and an
invalid/unknown timezone string failing loudly instead of silently falling
back to UTC.
"""

from __future__ import annotations

import datetime as dt

import pytest

from domolibrary.utils.convert import convert_utc_to_timezone


def test_convert_utc_to_timezone_naive_is_treated_as_utc():
    """A naive datetime is treated as already being in UTC."""
    naive_utc = dt.datetime(2024, 1, 1, 12, 0, 0)

    result = convert_utc_to_timezone(naive_utc, "America/Denver")

    assert result.tzinfo is not None
    # 2024-01-01 is standard time in Denver: UTC-7
    assert result == dt.datetime(2024, 1, 1, 5, 0, 0, tzinfo=result.tzinfo)


def test_convert_utc_to_timezone_aware_non_utc_input_is_normalized():
    """An aware input in a non-UTC offset is converted to UTC first."""
    aware_non_utc = dt.datetime(
        2024, 1, 1, 7, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=-5))
    )  # == 2024-01-01T12:00:00Z

    result = convert_utc_to_timezone(aware_non_utc, "America/Denver")

    assert result == dt.datetime(2024, 1, 1, 5, 0, 0, tzinfo=result.tzinfo)


def test_convert_utc_to_timezone_dst_spring_forward_boundary():
    """US spring-forward: 2024-03-10 07:00 UTC is the first instant of EDT.

    One minute earlier (06:59 UTC) is still standard time (EST, UTC-5); at
    07:00 UTC the US Eastern clock jumps straight from 01:59:59 to 03:00:00
    (EDT, UTC-4) - 2:00-2:59 AM local does not exist that day.
    """
    just_before = dt.datetime(2024, 3, 10, 6, 59, 0, tzinfo=dt.UTC)
    at_transition = dt.datetime(2024, 3, 10, 7, 0, 0, tzinfo=dt.UTC)

    before_local = convert_utc_to_timezone(just_before, "America/New_York")
    after_local = convert_utc_to_timezone(at_transition, "America/New_York")

    assert before_local.utcoffset() == dt.timedelta(hours=-5)
    assert before_local.hour == 1
    assert before_local.minute == 59

    assert after_local.utcoffset() == dt.timedelta(hours=-4)
    assert after_local.hour == 3
    assert after_local.minute == 0


def test_convert_utc_to_timezone_dst_fall_back_boundary():
    """US fall-back: 2024-11-03 06:00 UTC is the last instant of EDT.

    One minute later (06:01 UTC) has already fallen back to EST (UTC-5).
    """
    just_before = dt.datetime(2024, 11, 3, 5, 59, 0, tzinfo=dt.UTC)
    just_after = dt.datetime(2024, 11, 3, 6, 1, 0, tzinfo=dt.UTC)

    before_local = convert_utc_to_timezone(just_before, "America/New_York")
    after_local = convert_utc_to_timezone(just_after, "America/New_York")

    assert before_local.utcoffset() == dt.timedelta(hours=-4)
    assert after_local.utcoffset() == dt.timedelta(hours=-5)


def test_convert_utc_to_timezone_utc_passthrough():
    naive_utc = dt.datetime(2024, 6, 1, 0, 0, 0)

    result = convert_utc_to_timezone(naive_utc, "UTC")

    assert result.utcoffset() == dt.timedelta(0)
    assert result.replace(tzinfo=None) == naive_utc


def test_convert_utc_to_timezone_invalid_timezone_raises_value_error():
    """An unrecognized IANA timezone name fails loudly, not silently as UTC."""
    naive_utc = dt.datetime(2024, 1, 1, 12, 0, 0)

    with pytest.raises(ValueError, match="Unknown IANA timezone"):
        convert_utc_to_timezone(naive_utc, "Not/A_Real_Zone")


def test_convert_utc_to_timezone_empty_string_raises_value_error():
    naive_utc = dt.datetime(2024, 1, 1, 12, 0, 0)

    with pytest.raises(ValueError, match="Unknown IANA timezone"):
        convert_utc_to_timezone(naive_utc, "")
