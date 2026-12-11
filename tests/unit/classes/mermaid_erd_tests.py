"""Unit tests for Mermaid ERD rendering and ColumnRelationshipERConverter."""

from __future__ import annotations

from domolibrary.classes.subentity.column_relationship import (
    ColumnDirectness,
    ColumnRelationship,
    ColumnTransformationType,
)
from domolibrary.integrations.graphs.mermaid.column_relationship_erd_converter import (
    ColumnRelationshipERConverter,
)
from domolibrary.integrations.graphs.mermaid.mermaid_erd import (
    MermaidERColumn,
    MermaidERDiagram,
    MermaidEREntity,
    MermaidERRelationship,
)

# ---------------------------------------------------------------------------
# MermaidERColumn tests
# ---------------------------------------------------------------------------


class TestMermaidERColumn:
    def test_basic_column(self):
        col = MermaidERColumn(name="ID")
        assert col.to_string() == "        string ID"

    def test_typed_column(self):
        col = MermaidERColumn(name="Amount", col_type="int")
        assert col.to_string() == "        int Amount"

    def test_pk_column(self):
        col = MermaidERColumn(name="ID", key="PK")
        assert col.to_string() == "        string ID PK"

    def test_fk_column(self):
        col = MermaidERColumn(name="Parent_ID", key="FK")
        assert col.to_string() == "        string Parent_ID FK"

    def test_composite_key(self):
        col = MermaidERColumn(name="ID", key="PK, FK")
        assert col.to_string() == "        string ID PK, FK"


# ---------------------------------------------------------------------------
# MermaidEREntity tests
# ---------------------------------------------------------------------------


class TestMermaidEREntity:
    def test_entity_with_columns(self):
        entity = MermaidEREntity(id="ds-1", name="Source Dataset")
        entity.add_column(MermaidERColumn(name="ID", key="PK"))
        entity.add_column(MermaidERColumn(name="Name"))

        result = entity.to_string()
        assert "Source_Dataset {" in result
        assert "string ID PK" in result
        assert "string Name" in result
        assert "}" in result

    def test_entity_dedupes_columns(self):
        entity = MermaidEREntity(id="ds-1", name="Test")
        entity.add_column(MermaidERColumn(name="ID"))
        entity.add_column(MermaidERColumn(name="ID", key="PK"))
        assert len(entity.columns) == 1
        assert entity.columns[0].key == "PK"

    def test_entity_equality_by_id(self):
        e1 = MermaidEREntity(id="ds-1", name="Alpha")
        e2 = MermaidEREntity(id="ds-1", name="Beta")
        assert e1 == e2

    def test_mermaid_name_sanitization(self):
        entity = MermaidEREntity(id="ds-1", name="My Dataset (v2)")
        assert entity.mermaid_name == "My_Dataset_v2"


# ---------------------------------------------------------------------------
# MermaidERRelationship tests
# ---------------------------------------------------------------------------


class TestMermaidERRelationship:
    def test_one_to_one(self):
        e1 = MermaidEREntity(id="a", name="A")
        e2 = MermaidEREntity(id="b", name="B")
        rel = MermaidERRelationship(from_entity=e1, to_entity=e2, cardinality="||--||")
        assert rel.to_string() == "    A ||--|| B"

    def test_one_to_many_with_label(self):
        e1 = MermaidEREntity(id="a", name="A")
        e2 = MermaidEREntity(id="b", name="B")
        rel = MermaidERRelationship(
            from_entity=e1,
            to_entity=e2,
            cardinality="||--|{",
            label="ID → ID",
        )
        assert rel.to_string() == '    A ||--|{ B : "ID → ID"'

    def test_non_identifying_dashed_line(self):
        e1 = MermaidEREntity(id="a", name="A")
        e2 = MermaidEREntity(id="b", name="B")
        rel = MermaidERRelationship(
            from_entity=e1,
            to_entity=e2,
            cardinality="||--||",
            identifying=False,
        )
        result = rel.to_string()
        assert ".." in result
        assert "--" not in result.replace("..", "")


# ---------------------------------------------------------------------------
# MermaidERDiagram tests
# ---------------------------------------------------------------------------


class TestMermaidERDiagram:
    def test_empty_diagram(self):
        diagram = MermaidERDiagram()
        assert diagram.to_string() == "erDiagram"

    def test_simple_diagram(self):
        diagram = MermaidERDiagram(title="Test Lineage")
        e1 = MermaidEREntity(id="ds-1", name="Source")
        e1.add_column(MermaidERColumn(name="ID", key="PK"))
        e1.add_column(MermaidERColumn(name="Name"))
        e2 = MermaidEREntity(id="meta-1", name="Metadata")
        e2.add_column(MermaidERColumn(name="ID"))
        e2.add_column(MermaidERColumn(name="Title"))

        diagram.add_entity(e1)
        diagram.add_entity(e2)
        diagram.add_relationship(
            MermaidERRelationship(
                from_entity=e1,
                to_entity=e2,
                cardinality="||--||",
                label="ID → ID, Name → Title",
            )
        )

        result = diagram.to_string()
        assert result.startswith("erDiagram")
        assert "Source {" in result
        assert "Metadata {" in result
        assert "||--||" in result
        assert '"ID → ID, Name → Title"' in result

    def test_entity_deduplication(self):
        diagram = MermaidERDiagram()
        e1 = MermaidEREntity(id="ds-1", name="Source")
        e1.add_column(MermaidERColumn(name="ID"))
        e2 = MermaidEREntity(id="ds-1", name="Source")
        e2.add_column(MermaidERColumn(name="Name"))

        diagram.add_entity(e1)
        diagram.add_entity(e2)

        assert len(diagram.entities) == 1
        assert len(diagram.entities[0].columns) == 2

    def test_export_to_markdown(self):
        diagram = MermaidERDiagram(title="Test")
        e1 = MermaidEREntity(id="ds-1", name="Source")
        e1.add_column(MermaidERColumn(name="ID"))
        diagram.add_entity(e1)

        md = diagram.export_to_markdown()
        assert "# Test" in md
        assert "```mermaid" in md
        assert "erDiagram" in md


# ---------------------------------------------------------------------------
# ColumnRelationshipERConverter tests
# ---------------------------------------------------------------------------


class TestColumnRelationshipERConverter:
    def test_empty_relationships(self):
        diagram = ColumnRelationshipERConverter.convert(set(), title="Empty")
        assert len(diagram.entities) == 0
        assert len(diagram.relationships) == 0

    def test_identity_passthrough(self):
        rels = {
            ColumnRelationship(
                from_entity_id="meta-1",
                from_column="Page_ID",
                to_entity_id="lfv-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
        }
        diagram = ColumnRelationshipERConverter.convert(
            rels,
            entity_names={"lfv-1": "Source Dataset", "meta-1": "Metadata"},
        )

        assert len(diagram.entities) == 2
        assert len(diagram.relationships) == 1
        result = diagram.to_string()
        assert "Source_Dataset" in result
        assert "Metadata" in result
        assert "||--||" in result  # IDENTITY = one-to-one

    def test_aggregation_cardinality(self):
        rels = {
            ColumnRelationship(
                from_entity_id="gb-1",
                from_column="Page_ID",
                to_entity_id="meta-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
            ColumnRelationship(
                from_entity_id="gb-1",
                from_column="Count",
                to_entity_id="meta-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.AGGREGATION,
            ),
        }
        diagram = ColumnRelationshipERConverter.convert(rels)
        result = diagram.to_string()
        # AGGREGATION is many-to-one, which is stronger than one-to-one
        assert "}|--||" in result

    def test_join_marks_fk(self):
        rels = {
            ColumnRelationship(
                from_entity_id="sj-1",
                from_column="Page_ID",
                to_entity_id="lfv-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.JOIN,
                directness=ColumnDirectness.INDIRECT,
            ),
        }
        diagram = ColumnRelationshipERConverter.convert(rels)
        result = diagram.to_string()
        # JOIN columns should be marked FK
        assert "FK" in result
        # INDIRECT = non-identifying = dashed line
        assert ".." in result

    def test_transformation_label(self):
        rels = {
            ColumnRelationship(
                from_entity_id="tf-1",
                from_column="Email",
                to_entity_id="meta-1",
                to_column="Email",
                transformation_type=ColumnTransformationType.TRANSFORMATION,
                expression="LOWER",
            ),
        }
        diagram = ColumnRelationshipERConverter.convert(rels)
        result = diagram.to_string()
        assert "TRANSFORMATION" in result
        assert "LOWER" in result

    def test_rename_mapping(self):
        rels = {
            ColumnRelationship(
                from_entity_id="meta-1",
                from_column="Page_Name",
                to_entity_id="lfv-1",
                to_column="Title",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
        }
        diagram = ColumnRelationshipERConverter.convert(rels)
        result = diagram.to_string()
        # Rename should show arrow mapping
        assert "Page_Name→Title" in result

    def test_entity_names_fallback(self):
        rels = {
            ColumnRelationship(
                from_entity_id="abc-123",
                from_column="ID",
                to_entity_id="def-456",
                to_column="ID",
            ),
        }
        diagram = ColumnRelationshipERConverter.convert(rels)
        # Falls back to entity_id as name
        assert "abc_123" in diagram.to_string()
        assert "def_456" in diagram.to_string()


# ---------------------------------------------------------------------------
# Trace upstream tests
# ---------------------------------------------------------------------------


class TestTraceUpstream:
    def test_trace_from_entity(self):
        """Trace all columns upstream from a specific entity."""
        rels = {
            # publish → groupBy
            ColumnRelationship(
                from_entity_id="pub-1",
                from_column="Count",
                to_entity_id="gb-1",
                to_column="Count",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
            # groupBy → metadata
            ColumnRelationship(
                from_entity_id="gb-1",
                from_column="Count",
                to_entity_id="meta-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.AGGREGATION,
            ),
            ColumnRelationship(
                from_entity_id="gb-1",
                from_column="Page_ID",
                to_entity_id="meta-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
            # metadata → source
            ColumnRelationship(
                from_entity_id="meta-1",
                from_column="Page_ID",
                to_entity_id="lfv-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
            # Unrelated relationship (should be excluded)
            ColumnRelationship(
                from_entity_id="other-1",
                from_column="X",
                to_entity_id="unrelated-1",
                to_column="Y",
            ),
        }

        diagram = ColumnRelationshipERConverter.convert(
            rels,
            trace_from_entity="pub-1",
        )

        # Should include pub-1, gb-1, meta-1, lfv-1 but NOT other-1/unrelated-1
        entity_ids = {e.id for e in diagram.entities}
        assert "pub-1" in entity_ids
        assert "gb-1" in entity_ids
        assert "meta-1" in entity_ids
        assert "lfv-1" in entity_ids
        assert "other-1" not in entity_ids
        assert "unrelated-1" not in entity_ids

    def test_trace_specific_column(self):
        """Trace only a specific column upstream."""
        rels = {
            # publish → groupBy
            ColumnRelationship(
                from_entity_id="pub-1",
                from_column="Count",
                to_entity_id="gb-1",
                to_column="Count",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
            ColumnRelationship(
                from_entity_id="pub-1",
                from_column="Page_ID",
                to_entity_id="gb-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
            # groupBy → metadata (Count is aggregated from Page_ID)
            ColumnRelationship(
                from_entity_id="gb-1",
                from_column="Count",
                to_entity_id="meta-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.AGGREGATION,
            ),
            ColumnRelationship(
                from_entity_id="gb-1",
                from_column="Page_ID",
                to_entity_id="meta-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
            # metadata → source
            ColumnRelationship(
                from_entity_id="meta-1",
                from_column="Page_ID",
                to_entity_id="lfv-1",
                to_column="Page_ID",
                transformation_type=ColumnTransformationType.IDENTITY,
            ),
        }

        diagram = ColumnRelationshipERConverter.convert(
            rels,
            trace_from_entity="pub-1",
            trace_from_column="Count",
        )

        # Should only include relationships involving the Count column chain
        # pub-1.Count → gb-1.Count → meta-1.Page_ID → lfv-1.Page_ID
        result = diagram.to_string()
        assert "Count" in result
        assert "AGGREGATION" in result

    def test_trace_no_match_returns_empty(self):
        """Tracing a non-existent entity/column returns empty diagram."""
        rels = {
            ColumnRelationship(
                from_entity_id="a",
                from_column="X",
                to_entity_id="b",
                to_column="Y",
            ),
        }
        diagram = ColumnRelationshipERConverter.convert(
            rels,
            trace_from_entity="nonexistent",
        )
        assert len(diagram.entities) == 0

    def test_trace_chain_stops_at_source(self):
        """Trace stops when there are no more upstream relationships."""
        rels = {
            ColumnRelationship(
                from_entity_id="meta-1",
                from_column="ID",
                to_entity_id="lfv-1",
                to_column="ID",
            ),
        }
        diagram = ColumnRelationshipERConverter.convert(
            rels,
            trace_from_entity="meta-1",
        )
        entity_ids = {e.id for e in diagram.entities}
        assert entity_ids == {"meta-1", "lfv-1"}
