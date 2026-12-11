"""Unit tests for `domolibrary.classes.subentity.schedule`.

Covers domolibrary issue #1505's acceptance criteria on the library classes
(as opposed to `tests/unit/utils/quartz_cron_tests.py`, which tests the
parser module directly):

- `DomoCronSchedule.next_run_time` is actually computed from a 7-field
  Quartz `schedule_expression`, not left `None` forever.
- A cron-shaped-but-malformed `schedule_expression` raises
  `QuartzCronParseError` at construction (`__post_init__`) instead of
  silently producing an unscheduled-looking instance.
- `is_manual` inspects `advanced_schedule_json["type"]` instead of reading
  as MANUAL for every schedule that has no plain `schedule_expression`.
"""

from __future__ import annotations

import datetime as dt

import pytest

from domolibrary.classes.subentity.schedule import (
    DomoCronSchedule,
    ScheduleFrequencyEnum,
)
from domolibrary.utils.exceptions import QuartzCronParseError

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
# next_run_time is actually computed
# --------------------------------------------------------------------------


@pytest.mark.parametrize("expression", REAL_DOMO_SANDBOX_CRON_EXPRESSIONS)
def test_domo_cron_schedule_computes_next_run_time_for_real_expressions(expression):
    """Every real sandbox-instance expression populates `next_run_time` at
    construction time — issue #1505's core bug was that this field was a
    plain dataclass default nothing ever assigned to."""
    schedule = DomoCronSchedule(schedule_expression=expression, timezone="UTC")

    assert schedule.next_run_time is not None
    assert schedule.next_run_time.tzinfo is not None
    assert schedule.frequency != ScheduleFrequencyEnum.CUSTOM_CRON


def test_domo_cron_schedule_next_run_time_is_dst_correct():
    """A daily 08:00 America/New_York schedule keeps 08:00 local across the
    spring-forward transition, converting to two different UTC instants —
    a fixed-offset implementation would get one of these wrong."""
    schedule = DomoCronSchedule(
        schedule_expression="0 0 8 ? * * *", timezone="America/New_York"
    )

    before_transition = schedule.compute_next_run_time(
        after_utc=dt.datetime(2024, 3, 8, 0, 0, 0, tzinfo=dt.UTC)
    )
    assert before_transition == dt.datetime(2024, 3, 8, 13, 0, 0, tzinfo=dt.UTC)

    after_transition = schedule.compute_next_run_time(
        after_utc=dt.datetime(2024, 3, 10, 9, 0, 0, tzinfo=dt.UTC)
    )
    assert after_transition == dt.datetime(2024, 3, 10, 12, 0, 0, tzinfo=dt.UTC)


def test_domo_cron_schedule_next_run_time_fall_back_boundary():
    schedule = DomoCronSchedule(
        schedule_expression="0 0 8 ? * * *", timezone="America/New_York"
    )

    before_transition = schedule.compute_next_run_time(
        after_utc=dt.datetime(2024, 11, 2, 0, 0, 0, tzinfo=dt.UTC)
    )
    assert before_transition == dt.datetime(2024, 11, 2, 12, 0, 0, tzinfo=dt.UTC)

    after_transition = schedule.compute_next_run_time(
        after_utc=dt.datetime(2024, 11, 3, 12, 0, 0, tzinfo=dt.UTC)
    )
    assert after_transition == dt.datetime(2024, 11, 3, 13, 0, 0, tzinfo=dt.UTC)


def test_domo_cron_schedule_compute_next_run_time_returns_none_without_expression():
    schedule = DomoCronSchedule(advanced_schedule_json={"type": "DAY", "hour": 9})
    assert schedule.compute_next_run_time() is None


def test_domo_cron_schedule_compute_next_run_time_returns_none_for_simple_expression():
    """A non-cron simple expression (e.g. "DAILY") is not Quartz-shaped and
    is left alone — `next_run_time` stays `None` rather than guessed at."""
    schedule = DomoCronSchedule(schedule_expression="DAILY")
    assert schedule.next_run_time is None
    assert schedule.compute_next_run_time() is None


# --------------------------------------------------------------------------
# Malformed cron-shaped expressions fail loudly
# --------------------------------------------------------------------------


def test_domo_cron_schedule_raises_on_malformed_quartz_expression():
    """A 6/7-field-shaped expression with an invalid value raises
    QuartzCronParseError at construction — not a silent `None`
    `next_run_time`, which is the exact bug class issue #1505 describes."""
    with pytest.raises(QuartzCronParseError, match="out of range"):
        DomoCronSchedule(schedule_expression="0 0 25 ? * * *", timezone="UTC")


def test_domo_cron_schedule_raises_on_unsupported_quartz_token():
    with pytest.raises(QuartzCronParseError, match="unsupported Quartz token"):
        DomoCronSchedule(schedule_expression="0 0 20 ? * L *", timezone="UTC")


# --------------------------------------------------------------------------
# is_manual inspects advancedScheduleJson.type (issue #1505's sibling gap)
# --------------------------------------------------------------------------


def test_is_manual_false_for_advanced_schedule_json_without_plain_expression():
    """A schedule built entirely from `advancedScheduleJson` (no plain
    `scheduleExpression` string) used to always read as MANUAL, because
    `is_manual` fell back to checking `schedule_expression`, which
    defaults to `""` and matched the manual-marker set unconditionally."""
    schedule = DomoCronSchedule.from_dict(
        {
            "advancedScheduleJson": {
                "type": "DAY",
                "hour": 9,
                "minute": 0,
            }
        }
    )

    assert schedule.schedule_expression is None
    assert schedule.frequency == ScheduleFrequencyEnum.DAILY
    assert schedule.is_manual is False
    assert schedule.is_scheduled is True


def test_is_manual_true_for_advanced_schedule_json_type_manual():
    schedule = DomoCronSchedule.from_dict({"advancedScheduleJson": {"type": "MANUAL"}})

    assert schedule.is_manual is True
    assert schedule.is_scheduled is False


def test_is_manual_true_for_empty_schedule_expression():
    schedule = DomoCronSchedule(schedule_expression="")
    assert schedule.is_manual is True


def test_is_manual_false_for_real_cron_expression():
    schedule = DomoCronSchedule(schedule_expression="0 0 8 ? * * *", timezone="UTC")
    assert schedule.is_manual is False
