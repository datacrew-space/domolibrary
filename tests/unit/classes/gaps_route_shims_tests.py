"""The *Gaps route-shim classes are plain shims: constructible, and not Managers."""

import pytest

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.base.entities import DomoManager
from domolibrary.classes.DomoCardGaps import DomoCardGaps
from domolibrary.classes.DomoDataflowGaps import DomoDataflowGaps
from domolibrary.classes.DomoPageGaps import DomoPageGaps

GAPS_CLASSES = [DomoCardGaps, DomoDataflowGaps, DomoPageGaps]


@pytest.fixture
def auth():
    return DomoTokenAuth(domo_instance="example", domo_access_token="unused")


@pytest.mark.parametrize("gaps_cls", GAPS_CLASSES, ids=lambda c: c.__name__)
def test_gaps_class_constructs_from_auth(gaps_cls, auth):
    assert gaps_cls(auth=auth).auth is auth


@pytest.mark.parametrize("gaps_cls", GAPS_CLASSES, ids=lambda c: c.__name__)
def test_gaps_class_is_not_a_manager(gaps_cls):
    assert not issubclass(gaps_cls, DomoManager)
