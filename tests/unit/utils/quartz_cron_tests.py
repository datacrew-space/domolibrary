"""Unit tests for `domolibrary.utils.quartz_cron`.

Covers domolibrary issue #1505's acceptance criteria: 7-field Quartz cron
parsing (including `?`, `*/n`, comma lists, and named weekdays), a
DST-correct next-fire computation via `zoneinfo`, and loud failure
(`QuartzCronParseError`) on malformed input instead of a falsy result.

This module is a lift-and-harden of
an earlier script;
these tests mirror that script's own test coverage against the library's
maintained copy.
"""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from domolibrary.utils.exceptions import QuartzCronParseError
from domolibrary.utils.quartz_cron import (
    compute_next_fire_time,
    compute_next_run_time,
    parse_quartz_cron,
)

# The eight real trigger expressions from issue #1505, observed live on
# sandbox-instance.
REAL_DOMO_SANDBOX_CRON_EXPRESSIONS = [
    "0 0 20 ? * * *",
    "0 0 8 ? * * *",
    "0 46 */1 ? * * *",
    "0 12 16 ? * * *",
    "0 44 5 ? * * *",
    "0 0 * 1,10,20 * ? *",
    "0 0 23 ? * MON *",
    "0 00 1 ? * * *",
]


# --------------------------------------------------------------------------
# The eight real sandbox-instance expressions
# --------------------------------------------------------------------------


@pytest.mark.parametrize("expression", REAL_DOMO_SANDBOX_CRON_EXPRESSIONS)
def test_parse_and_compute_next_fire_time_for_real_sandbox_instance_expressions(
    expression,
):
    """Every real expression parses and yields a fire time strictly in the future."""
    cron = parse_quartz_cron(expression)

    after = dt.datetime(2024, 6, 15, 12, 0, 0, tzinfo=dt.UTC)
    next_fire = compute_next_fire_time(cron, after, ZoneInfo("UTC"))

    assert next_fire is not None
    assert next_fire > after
    assert next_fire.tzinfo is not None


def test_compute_next_fire_time_daily_before_and_after_time_of_day():
    """`0 0 8 ? * * *` — a daily 08:00 UTC schedule lands on the *next*
    08:00, not one already past."""
    cron = parse_quartz_cron("0 0 8 ? * * *")
    zone = ZoneInfo("UTC")

    before_8am = dt.datetime(2024, 6, 1, 7, 0, 0, tzinfo=dt.UTC)
    assert compute_next_fire_time(cron, before_8am, zone) == dt.datetime(
        2024, 6, 1, 8, 0, 0, tzinfo=dt.UTC
    )

    after_8am = dt.datetime(2024, 6, 1, 10, 0, 0, tzinfo=dt.UTC)
    assert compute_next_fire_time(cron, after_8am, zone) == dt.datetime(
        2024, 6, 2, 8, 0, 0, tzinfo=dt.UTC
    )


def test_compute_next_fire_time_step_field_every_hour():
    """`0 46 */1 ? * * *` — minute 46 of every hour."""
    cron = parse_quartz_cron("0 46 */1 ? * * *")

    after = dt.datetime(2024, 1, 1, 10, 50, 0, tzinfo=dt.UTC)
    next_fire = compute_next_fire_time(cron, after, ZoneInfo("UTC"))

    assert next_fire == dt.datetime(2024, 1, 1, 11, 46, 0, tzinfo=dt.UTC)


def test_compute_next_fire_time_multi_value_day_of_month_list():
    """`0 0 * 1,10,20 * ? *` — every hour on the 1st/10th/20th of the month."""
    cron = parse_quartz_cron("0 0 * 1,10,20 * ? *")

    after = dt.datetime(2024, 1, 5, 0, 0, 0, tzinfo=dt.UTC)
    next_fire = compute_next_fire_time(cron, after, ZoneInfo("UTC"))

    assert next_fire == dt.datetime(2024, 1, 10, 0, 0, 0, tzinfo=dt.UTC)


def test_compute_next_fire_time_named_day_of_week_mon():
    """`0 0 23 ? * MON *` — 23:00 every Monday. 2024-01-01 is itself a Monday."""
    cron = parse_quartz_cron("0 0 23 ? * MON *")

    after = dt.datetime(2024, 1, 1, 0, 0, 0, tzinfo=dt.UTC)
    next_fire = compute_next_fire_time(cron, after, ZoneInfo("UTC"))

    assert next_fire == dt.datetime(2024, 1, 1, 23, 0, 0, tzinfo=dt.UTC)


def test_parse_quartz_cron_question_mark_is_unconstrained():
    """`?` and `*` both mean "unconstrained" for matching purposes."""
    cron = parse_quartz_cron("0 0 8 ? * * *")
    assert cron.days_of_month is None
    assert cron.days_of_week is None


def test_parse_quartz_cron_accepts_6_field_expression_defaulting_year():
    """A 6-field expression (no year) defaults year to unconstrained."""
    cron = parse_quartz_cron("0 0 8 ? * *")
    assert cron.years is None


# --------------------------------------------------------------------------
# DST boundaries — the actual point of "computed via zoneinfo, never a
# fixed offset". A fixed-offset implementation would apply the same UTC
# shift on both sides of the transition; these pin down that it doesn't.
# --------------------------------------------------------------------------


def test_compute_next_fire_time_dst_spring_forward_boundary():
    """`0 0 8 ? * * *` in America/New_York across 2024-03-10 (EST -> EDT)."""
    cron = parse_quartz_cron("0 0 8 ? * * *")
    zone = ZoneInfo("America/New_York")

    before_transition = dt.datetime(2024, 3, 8, 0, 0, 0, tzinfo=dt.UTC)
    next_fire_before = compute_next_fire_time(cron, before_transition, zone)
    # 08:00 EST (UTC-5) on 2024-03-08
    assert next_fire_before == dt.datetime(2024, 3, 8, 13, 0, 0, tzinfo=dt.UTC)

    after_transition = dt.datetime(2024, 3, 10, 9, 0, 0, tzinfo=dt.UTC)
    next_fire_after = compute_next_fire_time(cron, after_transition, zone)
    # 08:00 EDT (UTC-4) on 2024-03-10, the day DST starts
    assert next_fire_after == dt.datetime(2024, 3, 10, 12, 0, 0, tzinfo=dt.UTC)


def test_compute_next_fire_time_dst_fall_back_boundary():
    """`0 0 8 ? * * *` in America/New_York across 2024-11-03 (EDT -> EST)."""
    cron = parse_quartz_cron("0 0 8 ? * * *")
    zone = ZoneInfo("America/New_York")

    before_transition = dt.datetime(2024, 11, 2, 0, 0, 0, tzinfo=dt.UTC)
    next_fire_before = compute_next_fire_time(cron, before_transition, zone)
    # 08:00 EDT (UTC-4) on 2024-11-02
    assert next_fire_before == dt.datetime(2024, 11, 2, 12, 0, 0, tzinfo=dt.UTC)

    after_transition = dt.datetime(2024, 11, 3, 12, 0, 0, tzinfo=dt.UTC)
    next_fire_after = compute_next_fire_time(cron, after_transition, zone)
    # 08:00 EST (UTC-5) on 2024-11-03, the day DST ends
    assert next_fire_after == dt.datetime(2024, 11, 3, 13, 0, 0, tzinfo=dt.UTC)


# --------------------------------------------------------------------------
# Loud failure — the actual bug class issue #1505 is about. A malformed
# expression must raise QuartzCronParseError, never a falsy "not a cron".
# --------------------------------------------------------------------------


def test_parse_quartz_cron_rejects_7_field_expression_wrong_by_one_field():
    """An 8-field expression (one field too many) is rejected outright —
    this is the exact shape of the pre-fix bug: a real 7-field Domo Quartz
    expression used to fail the old `<= 6` field-count check."""
    with pytest.raises(QuartzCronParseError, match="6 or 7"):
        parse_quartz_cron("0 0 20 ? * * * *")


def test_parse_quartz_cron_rejects_5_field_standard_unix_cron():
    """Standard 5-field cron (no seconds, no year) is a different dialect."""
    with pytest.raises(QuartzCronParseError, match="6 or 7"):
        parse_quartz_cron("0 6 * * *")


def test_parse_quartz_cron_rejects_unsupported_quartz_token():
    with pytest.raises(QuartzCronParseError, match="unsupported Quartz token"):
        parse_quartz_cron("0 0 8 L * ? *")


def test_parse_quartz_cron_rejects_out_of_range_value():
    with pytest.raises(QuartzCronParseError, match="out of range"):
        parse_quartz_cron("0 0 99 ? * * *")


def test_parse_quartz_cron_rejects_garbage_value():
    with pytest.raises(QuartzCronParseError, match="invalid value"):
        parse_quartz_cron("0 0 8 ? * XYZ *")


def test_compute_next_run_time_rejects_unknown_timezone():
    with pytest.raises(QuartzCronParseError, match="unknown schedule timezone"):
        compute_next_run_time("0 0 8 ? * * *", "Not/A_Real_Zone")


def test_compute_next_run_time_defaults_to_utc_when_timezone_falsy():
    result = compute_next_run_time(
        "0 0 8 ? * * *",
        None,
        after_utc=dt.datetime(2024, 6, 1, 0, 0, 0, tzinfo=dt.UTC),
    )
    assert result == dt.datetime(2024, 6, 1, 8, 0, 0, tzinfo=dt.UTC)
