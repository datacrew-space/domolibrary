"""Every DomoEntity subclass compares and hashes by id and never recurses.

A subclass decorated with a plain ``@dataclass`` used to regenerate a
field-by-field ``__eq__`` (and set ``__hash__`` to None). Fields holding a
subentity that points back at its parent then compared each other forever.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import importlib
import inspect
import pkgutil
from unittest.mock import MagicMock

import pytest

import domolibrary.auth as dmda
import domolibrary.classes as dmcl
from domolibrary.auth import token as dmda_token
from domolibrary.base.entities import DomoEntity
from domolibrary.classes.DomoAccount.account_default import DomoAccount_Default
from domolibrary.classes.DomoAccount.account_oauth import DomoAccount_OAuth
from domolibrary.classes.DomoAccount.core import DomoAccount
from domolibrary.classes.DomoBeastMode.core import DomoBeastMode


def _import_all_classes() -> None:
    for module in pkgutil.walk_packages(dmcl.__path__, f"{dmcl.__name__}."):
        importlib.import_module(module.name)


def _all_subclasses(cls: type) -> set[type]:
    found: set[type] = set()
    for sub in cls.__subclasses__():
        found.add(sub)
        found |= _all_subclasses(sub)
    return found


_import_all_classes()
ENTITY_CLASSES = sorted(
    (c for c in _all_subclasses(DomoEntity) if not inspect.isabstract(c)),
    key=lambda c: (c.__module__, c.__name__),
)


# Subclasses that deliberately define their own __eq__ (not dataclass-generated).
def _defines_own_eq(cls: type) -> bool:
    """True when ``cls`` carries a hand-written ``__eq__`` rather than the id-based base one.

    The base ``__init_subclass__`` installs ``DomoEntity.__eq__`` in every
    subclass body, so identity with that function marks the generic case.
    A dataclass-generated function (code filename "<string>") is never
    acceptable and is counted as hand-written so the generic tests fail on it.
    """
    eq = vars(cls).get("__eq__")
    return (
        eq is not None
        and eq is not DomoEntity.__eq__
        and eq.__code__.co_filename != "<string>"
    )


CUSTOM_EQ = [c for c in ENTITY_CLASSES if _defines_own_eq(c)]
GENERIC_EQ = [c for c in ENTITY_CLASSES if c not in CUSTOM_EQ]


@pytest.fixture
def auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="t"
    )


def _dummy(annotation: object) -> object:
    """A throwaway value for a required constructor field, chosen from its annotation."""
    text = str(annotation).lower()
    for marker, value in (
        ("datetime", dt.datetime(2026, 1, 1, tzinfo=dt.UTC)),
        ("dict", {}),
        ("list", []),
        ("bool", False),
        ("int", 0),
        ("float", 0.0),
        ("str", "x"),
    ):
        if marker in text:
            return value
    return MagicMock()


def _build(cls: type, auth, entity_id: str):
    """Build ``cls`` with the given id, filling any other required fields with dummies."""
    given = {"id": entity_id, "auth": auth, "raw": {}}
    required = {
        f.name: _dummy(f.type)
        for f in dataclasses.fields(cls)
        if f.init
        and f.name not in given
        and f.default is dataclasses.MISSING
        and f.default_factory is dataclasses.MISSING
    }
    return cls(**given, **required)


def _ids(classes):
    return [f"{c.__module__.rsplit('.', 1)[-1]}.{c.__name__}" for c in classes]


def test_discovery_finds_the_entity_classes():
    assert len(ENTITY_CLASSES) > 30
    assert len(GENERIC_EQ) > 30, "generic set is empty: the classifier is broken"
    assert DomoBeastMode in GENERIC_EQ


@pytest.mark.parametrize("cls", GENERIC_EQ, ids=_ids(GENERIC_EQ))
def test_equality_is_by_id_and_does_not_recurse(cls, auth):
    assert _build(cls, auth, "1") == _build(cls, auth, "1")
    assert _build(cls, auth, "1") != _build(cls, auth, "2")


@pytest.mark.parametrize("cls", GENERIC_EQ, ids=_ids(GENERIC_EQ))
def test_hash_is_consistent_with_equality(cls, auth):
    a, b = _build(cls, auth, "1"), _build(cls, auth, "1")
    assert hash(a) == hash(b)
    assert len({a, b, _build(cls, auth, "2")}) == 2


@pytest.mark.parametrize("cls", GENERIC_EQ, ids=_ids(GENERIC_EQ))
def test_comparison_with_a_non_entity_is_not_implemented(cls, auth):
    entity = _build(cls, auth, "1")
    assert entity.__eq__("1") is NotImplemented
    assert entity != "1"


@pytest.mark.parametrize("cls", CUSTOM_EQ, ids=_ids(CUSTOM_EQ))
def test_custom_equality_does_not_recurse_and_matches_same_id(cls, auth):
    assert _build(cls, auth, "1") == _build(cls, auth, "1")


@pytest.mark.parametrize("cls", CUSTOM_EQ, ids=_ids(CUSTOM_EQ))
def test_custom_equality_has_a_consistent_hash(cls, auth):
    a, b = _build(cls, auth, "1"), _build(cls, auth, "1")
    assert hash(a) == hash(b)
    assert len({a, b}) == 1


@pytest.mark.parametrize("cls", [DomoAccount_Default, DomoAccount, DomoAccount_OAuth])
def test_account_equality_includes_the_instance(cls):
    here = dmda_token.DomoTokenAuth(domo_instance="here", domo_access_token="t")
    there = dmda_token.DomoTokenAuth(domo_instance="there", domo_access_token="t")

    assert _build(cls, here, "1") == _build(cls, here, "1")
    assert _build(cls, here, "1") != _build(cls, there, "1")
    assert hash(_build(cls, here, "1")) != hash(_build(cls, there, "1"))
