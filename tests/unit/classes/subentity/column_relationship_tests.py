"""Unit tests for ColumnRelationship, ColumnTransformationType, and ColumnDirectness."""

from domolibrary.classes.subentity.column_relationship import (
    ColumnDirectness,
    ColumnRelationship,
    ColumnTransformationType,
)


class TestColumnTransformationType:
    """Tests for ColumnTransformationType enum."""

    def test_direct_types(self):
        assert ColumnTransformationType.IDENTITY.value == "IDENTITY"
        assert ColumnTransformationType.TRANSFORMATION.value == "TRANSFORMATION"
        assert ColumnTransformationType.AGGREGATION.value == "AGGREGATION"

    def test_indirect_types(self):
        assert ColumnTransformationType.JOIN.value == "JOIN"
        assert ColumnTransformationType.GROUP_BY.value == "GROUP_BY"
        assert ColumnTransformationType.FILTER.value == "FILTER"
        assert ColumnTransformationType.SORT.value == "SORT"
        assert ColumnTransformationType.WINDOW.value == "WINDOW"
        assert ColumnTransformationType.CONDITIONAL.value == "CONDITIONAL"

    def test_default_is_identity(self):
        assert ColumnTransformationType.default == ColumnTransformationType.IDENTITY


class TestColumnDirectness:
    """Tests for ColumnDirectness enum."""

    def test_values(self):
        assert ColumnDirectness.DIRECT.value == "DIRECT"
        assert ColumnDirectness.INDIRECT.value == "INDIRECT"

    def test_default_is_direct(self):
        assert ColumnDirectness.default == ColumnDirectness.DIRECT


class TestColumnRelationship:
    """Tests for ColumnRelationship dataclass."""

    def test_basic_construction(self):
        r = ColumnRelationship(
            from_entity_id="view-1",
            from_column="Name",
            to_entity_id="ds-2",
            to_column="Name",
        )
        assert r.from_entity_id == "view-1"
        assert r.from_column == "Name"
        assert r.to_entity_id == "ds-2"
        assert r.to_column == "Name"
        assert r.transformation_type == ColumnTransformationType.IDENTITY
        assert r.directness == ColumnDirectness.DIRECT

    def test_aggregation(self):
        r = ColumnRelationship(
            from_entity_id="view-1",
            from_column="total",
            to_entity_id="ds-2",
            to_column="amount",
            transformation_type=ColumnTransformationType.AGGREGATION,
            directness=ColumnDirectness.DIRECT,
        )
        assert r.is_direct is True
        assert r.is_identity is False

    def test_indirect_join(self):
        r = ColumnRelationship(
            from_entity_id="view-1",
            from_column="Id",
            to_entity_id="ds-3",
            to_column="Id",
            transformation_type=ColumnTransformationType.JOIN,
            directness=ColumnDirectness.INDIRECT,
        )
        assert r.is_indirect is True
        assert r.is_direct is False

    def test_equality(self):
        r1 = ColumnRelationship(
            from_entity_id="v1",
            from_column="A",
            to_entity_id="d1",
            to_column="B",
        )
        r2 = ColumnRelationship(
            from_entity_id="v1",
            from_column="A",
            to_entity_id="d1",
            to_column="B",
        )
        assert r1 == r2

    def test_inequality_different_column(self):
        r1 = ColumnRelationship(
            from_entity_id="v1",
            from_column="A",
            to_entity_id="d1",
            to_column="B",
        )
        r2 = ColumnRelationship(
            from_entity_id="v1",
            from_column="A",
            to_entity_id="d1",
            to_column="C",
        )
        assert r1 != r2

    def test_inequality_different_type(self):
        r1 = ColumnRelationship(
            from_entity_id="v1",
            from_column="A",
            to_entity_id="d1",
            to_column="A",
            transformation_type=ColumnTransformationType.IDENTITY,
        )
        r2 = ColumnRelationship(
            from_entity_id="v1",
            from_column="A",
            to_entity_id="d1",
            to_column="A",
            transformation_type=ColumnTransformationType.JOIN,
            directness=ColumnDirectness.INDIRECT,
        )
        assert r1 != r2

    def test_hash_in_set(self):
        """ColumnRelationships with same fields should deduplicate in a set."""
        r1 = ColumnRelationship(
            from_entity_id="v1",
            from_column="A",
            to_entity_id="d1",
            to_column="B",
        )
        r2 = ColumnRelationship(
            from_entity_id="v1",
            from_column="A",
            to_entity_id="d1",
            to_column="B",
        )
        s = {r1, r2}
        assert len(s) == 1

    def test_process_id_optional(self):
        r = ColumnRelationship(
            from_entity_id="df-1",
            from_column="total",
            to_entity_id="ds-1",
            to_column="amount",
            transformation_type=ColumnTransformationType.AGGREGATION,
            process_id="tile-42",
        )
        assert r.process_id == "tile-42"

    def test_expression_optional(self):
        r = ColumnRelationship(
            from_entity_id="v1",
            from_column="delivery_time",
            to_entity_id="d1",
            to_column="placed_on",
            transformation_type=ColumnTransformationType.TRANSFORMATION,
            expression="DATEDIFF(minute, placed_on, delivered_on)",
        )
        assert r.expression == "DATEDIFF(minute, placed_on, delivered_on)"

    def test_to_column_optional(self):
        """INDIRECT relationships may reference a dataset without a specific column."""
        r = ColumnRelationship(
            from_entity_id="v1",
            from_column="result",
            to_entity_id="d1",
            to_column=None,
            transformation_type=ColumnTransformationType.FILTER,
            directness=ColumnDirectness.INDIRECT,
        )
        assert r.to_column is None
