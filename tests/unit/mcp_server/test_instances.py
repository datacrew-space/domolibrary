"""Behavior tests for deterministic instance resolution + discovery."""

import pytest

from domolibrary.mcp_server.instances import (
    DomoInstance,
    InstanceResolutionError,
    list_my_domo_instances,
    resolve_instance,
)

REGISTRY = [
    DomoInstance(
        slug="sandbox-instance", display_name="Sandbox Instance", aliases=["sandbox"]
    ),
    DomoInstance(
        slug="example-instance", display_name="Example", aliases=["ex", "sandbox"]
    ),
]


def test_resolves_by_exact_slug():
    assert resolve_instance("sandbox-instance", REGISTRY).slug == "sandbox-instance"


def test_resolves_by_unique_alias():
    assert resolve_instance("ex", REGISTRY).slug == "example-instance"


def test_resolves_by_display_name_case_insensitive():
    assert resolve_instance("sandbox instance", REGISTRY).slug == "sandbox-instance"


def test_unknown_name_raises_with_candidates():
    with pytest.raises(InstanceResolutionError) as exc:
        resolve_instance("nope", REGISTRY)
    slugs = {c["slug"] for c in exc.value.candidates}
    assert slugs == {"sandbox-instance", "example-instance"}


def test_ambiguous_alias_raises_no_silent_pick():
    # "sandbox" is an alias on both entries -> must not auto-pick
    with pytest.raises(InstanceResolutionError):
        resolve_instance("sandbox", REGISTRY)


def test_catalog_excludes_tokens():
    reg = [
        DomoInstance(slug="x", display_name="X", aliases=["y"], bearer_token="SECRET")
    ]
    catalog = list_my_domo_instances(reg)
    assert catalog == [{"slug": "x", "display_name": "X", "aliases": ["y"]}]
    assert "SECRET" not in str(catalog)
