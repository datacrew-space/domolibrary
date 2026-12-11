"""DomoBeastMode equality is id-based and must not recurse through its Template subentity."""

from __future__ import annotations

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoBeastMode.core import DomoBeastMode


def _beast_mode(bm_id: str) -> DomoBeastMode:
    auth = dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="t"
    )
    return DomoBeastMode(id=bm_id, auth=auth, raw={})


def test_same_id_beast_modes_are_equal():
    assert _beast_mode("1") == _beast_mode("1")


def test_different_id_beast_modes_are_not_equal():
    assert _beast_mode("1") != _beast_mode("2")


def test_template_subentity_compares_without_recursing():
    a, b = _beast_mode("1"), _beast_mode("1")
    assert a.Template == b.Template
