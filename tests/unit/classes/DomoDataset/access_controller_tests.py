"""Offline tests for DomoDatasetAccessController's relationship -> access mapping.

This surface had zero coverage. The mapping used to resolve every read-only
relationship type (and its fallback) UP to CAN_SHARE, so asking for "viewer"
granted re-share rights — verified live against sandbox-instance on 2026-08-31,
where a HAS_ACCESS_VIEWER grant landed as `"accessLevel": "CAN_SHARE"`.

These tests pin the refusal so the escalation cannot come back.
"""

import pytest

from domolibrary.classes.DomoDataset.access_controller import (
    DomoDatasetAccessController,
    ShareDataset_UnsupportedAccessLevel,
)
from domolibrary.classes.subentity.Relationships import RelationshipType
from domolibrary.routes.dataset.sharing import ShareDataset_AccessLevelEnum

_map = DomoDatasetAccessController._map_relationship_to_dataset_access


# --- the levels Domo genuinely has ------------------------------------------


@pytest.mark.parametrize(
    ("relationship_type", "expected"),
    [
        (RelationshipType.HAS_ACCESS_OWNER, ShareDataset_AccessLevelEnum.CO_OWNER),
        (RelationshipType.HAS_ACCESS_ADMIN, ShareDataset_AccessLevelEnum.CAN_SHARE),
        (RelationshipType.HAS_ACCESS_EDITOR, ShareDataset_AccessLevelEnum.CAN_EDIT),
    ],
)
def test_supported_relationship_types_map_without_widening(relationship_type, expected):
    assert _map(relationship_type) is expected


# --- the levels Domo does NOT have: refuse, never upgrade --------------------


@pytest.mark.parametrize(
    "relationship_type",
    [
        RelationshipType.HAS_ACCESS_VIEWER,
        RelationshipType.HAS_ACCESS_CONTRIBUTOR,
    ],
)
def test_read_only_relationship_types_are_refused_not_escalated(relationship_type):
    """The regression this guards: these both used to return CAN_SHARE."""
    with pytest.raises(ShareDataset_UnsupportedAccessLevel) as excinfo:
        _map(relationship_type)

    assert excinfo.value.relationship_type is relationship_type


def test_default_relationship_type_is_refused():
    """`RelationshipType.default` is HAS_ACCESS_VIEWER, so the DEFAULT path
    escalated. It must now refuse rather than silently grant CAN_SHARE."""
    with pytest.raises(ShareDataset_UnsupportedAccessLevel):
        _map(RelationshipType.default)


@pytest.mark.parametrize(
    "relationship_type",
    [
        RelationshipType.IS_MEMBER_OF,
        RelationshipType.IS_TAGGED_WITH,
        RelationshipType.USES_DATA_FROM,
    ],
)
def test_unrelated_relationship_types_fall_through_to_refusal(relationship_type):
    """The old fallback was CAN_SHARE, so ANY unmapped value granted re-share."""
    with pytest.raises(ShareDataset_UnsupportedAccessLevel):
        _map(relationship_type)


def test_refusal_names_the_requested_level_and_the_supported_ones():
    """The error has to be actionable: what you asked for, and what you may ask
    for instead."""
    with pytest.raises(ShareDataset_UnsupportedAccessLevel) as excinfo:
        _map(RelationshipType.HAS_ACCESS_VIEWER)

    message = str(excinfo.value)
    assert "HAS_ACCESS_VIEWER" in message
    for level in ShareDataset_AccessLevelEnum:
        assert level.value in message


def test_supported_list_matches_the_enum_exactly():
    """If Domo ever gains a read-only level, this test fails and forces the
    mapping to be revisited rather than left refusing something now valid."""
    with pytest.raises(ShareDataset_UnsupportedAccessLevel) as excinfo:
        _map(RelationshipType.HAS_ACCESS_VIEWER)

    assert excinfo.value.supported == [
        level.value for level in ShareDataset_AccessLevelEnum
    ]


def test_no_relationship_type_maps_to_can_share_except_admin():
    """CAN_SHARE confers re-share rights. Exactly one relationship type —
    HAS_ACCESS_ADMIN, which means 'can manage permissions' — may resolve to it.
    Every other type must either map lower or refuse."""
    escalated = []
    for relationship_type in RelationshipType:
        try:
            level = _map(relationship_type)
        except ShareDataset_UnsupportedAccessLevel:
            continue
        if (
            level is ShareDataset_AccessLevelEnum.CAN_SHARE
            and relationship_type is not RelationshipType.HAS_ACCESS_ADMIN
        ):
            escalated.append(relationship_type.name)

    assert not escalated, f"privilege escalation reintroduced for: {escalated}"
