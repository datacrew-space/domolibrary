"""Ratchet tests: emitted dicts use the real OSI spec's field names.

Source of truth: ``core-spec/spec.yaml`` at
https://github.com/open-semantic-interchange/OSI (now hosted as Apache
Ossie, https://github.com/apache/ossie). Verified live against both:
  - the ``osi-0.1.1-rc1`` tag (what this repo's PRD names as the target
    version)
  - the current ``main`` branch draft, version ``0.2.0.dev0``

Both versions agree on the ``metrics[]`` object's field set (0.2.0.dev0
adds ``datatype``, which 0.1.1 didn't have at all — everything else is
identical): ``name``, ``expression`` (nested ``dialects[]``, not a flat
string), ``description``, ``datatype``, ``ai_context``, ``custom_extensions``.
Neither version has an ``aggregation`` or ``data_type`` field on a metric —
those were never real OSI fields; this test is the ratchet that stops them
recurring.

Scope note: only ``OsiMetric`` gets a spec-field-name ratchet here.
``OsiEntity``, ``OsiDimension``, ``OsiRelationship``, and the per-table
``OsiSemanticModel`` shape do NOT correspond 1:1 to any object in the real
OSI spec at any checked version — the spec has no standalone "entity"
object (join keys are a dataset's ``primary_key``/``unique_keys`` plus
top-level ``relationships`` with ``from_columns``/``to_columns`` arrays),
no separate "dimension" list (dimensions are ``fields[]`` with an optional
nested ``dimension: {is_time}`` marker), and a semantic model is ONE object
containing MANY datasets — not one OSI object per source table the way
this module currently emits one ``OsiSemanticModel`` per Domo table. This
is a genuine, larger architectural gap than field renaming can fix; it is
tracked as a follow-up rather than asserted here as if a rename would
close it (see PR discussion / follow-up issue).
"""

from __future__ import annotations

import pytest

from domolibrary.integrations.osi.models import OsiMetric

# OSI metrics[] object field names — core-spec/spec.yaml, confirmed
# identical in shape at osi-0.1.1-rc1 and 0.2.0.dev0 (datatype added in
# 0.2.0.dev0; this repo does not currently emit the optional ai_context).
_OSI_METRIC_FIELD_NAMES = {
    "name",
    "expression",
    "description",
    "datatype",
    "ai_context",
    "custom_extensions",
}

# OSI custom_extensions[] block field names — identical across every
# object type (semantic_model, datasets, relationships, fields, metrics)
# and both checked spec versions.
_OSI_CUSTOM_EXTENSIONS_FIELD_NAMES = {"vendor_name", "data"}

# The expression.dialects[] entry shape — identical across fields and
# metrics, both checked spec versions.
_OSI_EXPRESSION_DIALECT_FIELD_NAMES = {"dialect", "expression"}


@pytest.mark.unit
def test_osi_metric_to_dict_keys_are_all_real_spec_fields():
    """Every key OsiMetric.to_dict() emits is a real OSI metrics[] field.

    This is the ratchet: it fails immediately if a Domo-vendor-only concept
    (e.g. a top-level "aggregation") gets added back to the OSI-level dict
    instead of domo_extensions.
    """
    metric = OsiMetric(
        name="total_revenue",
        expression="SUM(revenue)",
        datatype="DECIMAL",
        description="Total revenue",
        domo_extensions={"beastmode_template_id": 1, "aggregation": "sum"},
    )
    result = metric.to_dict()

    unknown_keys = set(result.keys()) - _OSI_METRIC_FIELD_NAMES
    assert not unknown_keys, (
        f"OsiMetric.to_dict() emitted non-spec key(s) {unknown_keys} — "
        "Domo-vendor-derived data belongs in custom_extensions, not the "
        "OSI-level dict."
    )
    # Sanity: still a genuinely useful set of keys, not a vacuously-passing
    # empty dict.
    assert {"name", "expression", "datatype", "description"} <= set(result.keys())


@pytest.mark.unit
def test_osi_metric_expression_uses_dialects_shape():
    """expression is {"dialects": [{"dialect", "expression"}]}, not a flat string."""
    metric = OsiMetric(name="m", expression="SUM(x)")
    result = metric.to_dict()

    assert isinstance(result["expression"], dict)
    assert set(result["expression"].keys()) == {"dialects"}
    assert isinstance(result["expression"]["dialects"], list)
    for dialect_entry in result["expression"]["dialects"]:
        assert set(dialect_entry.keys()) == _OSI_EXPRESSION_DIALECT_FIELD_NAMES


@pytest.mark.unit
def test_osi_metric_custom_extensions_block_keys_match_spec():
    """Each custom_extensions[] entry has exactly {vendor_name, data}."""
    metric = OsiMetric(
        name="m", expression="SUM(x)", domo_extensions={"dataset_id": "ds-1"}
    )
    result = metric.to_dict()

    assert len(result["custom_extensions"]) == 1
    entry = result["custom_extensions"][0]
    assert set(entry.keys()) == _OSI_CUSTOM_EXTENSIONS_FIELD_NAMES
    assert entry["vendor_name"] == "DOMO"


@pytest.mark.unit
def test_osi_metric_never_emits_removed_domo_only_top_level_keys():
    """Explicit regression guard for the two fields this PR removed from the
    OSI-level output: 'aggregation' and 'data_type' (the pre-existing wrong
    spelling — the real spec field is 'datatype')."""
    metric = OsiMetric(
        name="m",
        expression="SUM(x)",
        domo_extensions={"aggregation": "sum", "functions": ["SUM"]},
    )
    result = metric.to_dict()
    assert "aggregation" not in result
    assert "data_type" not in result
    # The information is still there — just vendor-scoped, not OSI-level.
    assert result["custom_extensions"][0]["data"]["aggregation"] == "sum"
