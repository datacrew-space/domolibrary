"""Offline unit tests for `DomoAccessToken.days_till_expiration`.

Regression coverage for the `convert_epoch_millisecond_to_datetime`
timezone-aware fix: `expiration_date` is now an aware UTC datetime, so this
property must diff it against an aware `now()` too, or it raises
`TypeError: can't subtract offset-naive and offset-aware datetimes`.

Deliberately offline (no live Domo calls) - constructs `DomoAccessToken`
directly rather than going through `access_token_tests.py`, which is marked
integration/live in `tests/conftest.py`.
"""

from __future__ import annotations

import datetime as dt

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoInstanceConfig.access_token import DomoAccessToken

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance",
    domo_access_token="test-access-token",
)


def _make_token(expiration_date) -> DomoAccessToken:
    return DomoAccessToken(
        auth=token_auth,
        id="1",
        raw={},
        name="test-token",
        expiration_date=expiration_date,
    )


def test_days_till_expiration_does_not_raise_with_aware_expiration_date():
    """Aware `expiration_date` diffed against aware `now()` must not raise."""
    expiration_date = dt.datetime.now(dt.UTC) + dt.timedelta(days=10)

    token = _make_token(expiration_date)

    # Would raise TypeError before the fix if this compared against a naive now().
    assert token.days_till_expiration in (9, 10)


def test_days_till_expiration_from_epoch_millisecond_is_aware_and_correct():
    """`expiration_date` set from a raw epoch-ms int converts via
    `convert_epoch_millisecond_to_datetime` in `__post_init__`, and the
    resulting property still works end to end.
    """
    ten_days_from_now = dt.datetime.now(dt.UTC) + dt.timedelta(days=10)
    epoch_ms = int(ten_days_from_now.timestamp() * 1000)

    token = _make_token(epoch_ms)

    assert token.expiration_date.tzinfo is not None
    assert token.days_till_expiration in (9, 10)
