"""Unit tests for ViewDefinition.column_relationships property."""

from domolibrary.classes.DomoDataset.view_definition import ViewDefinition
from domolibrary.classes.subentity.column_relationship import (
    ColumnDirectness,
    ColumnTransformationType,
)


def _make_view_dict(
    *,
    view_id: str = "view-123",
    base_dataset_id: str = "ds-base",
    base_alias: str = "base",
    columns: list[dict] | None = None,
    column_mapping: dict | None = None,
    where_columns: dict | None = None,
    calculated_columns: dict | None = None,
    joins: list[dict] | None = None,
) -> dict:
    """Build a minimal API response dict for ViewDefinition.from_dict."""
    if columns is None:
        columns = [{"name": "Name", "id": "Name", "type": "STRING"}]
    if column_mapping is None:
        column_mapping = {
            "Name": {
                "formattedExpression": f"`{base_alias}`.`Name`",
                "type": "STRING",
            }
        }
    if joins is None:
        joins = []

    mapping = {"columnInfo": column_mapping}
    if where_columns:
        mapping["where"] = {"columnInfo": where_columns}
    if calculated_columns:
        mapping["calculated"] = {"columnInfo": calculated_columns}

    return {
        "name": "Test View",
        "dataSourceId": view_id,
        "versionId": 1,
        "tables": [{"columns": columns}],
        "viewTemplate": {
            "select": {
                "selectBody": {
                    "fromItem": {
                        "name": f"`{base_dataset_id}`",
                        "alias": {"name": base_alias},
                    },
                    "joins": joins,
                }
            },
            "selectString": "SELECT * FROM base",
            "fromItemInfo": {
                "mapping": mapping,
            },
        },
    }


class TestViewDefinitionColumnRelationships:
    """Tests for ViewDefinition.column_relationships."""

    def test_identity_passthrough(self):
        """A simple column mapping produces a DIRECT/IDENTITY relationship."""
        obj = _make_view_dict()
        vd = ViewDefinition.from_dict(obj)
        rels = vd.column_relationships

        assert len(rels) == 1
        rel = next(iter(rels))
        assert rel.from_entity_id == "view-123"
        assert rel.from_column == "Name"
        assert rel.to_entity_id == "ds-base"
        assert rel.to_column == "Name"
        assert rel.transformation_type == ColumnTransformationType.IDENTITY
        assert rel.directness == ColumnDirectness.DIRECT

    def test_aggregated_column(self):
        """An aggregated column produces DIRECT/AGGREGATION."""
        obj = _make_view_dict(
            column_mapping={
                "total": {
                    "formattedExpression": "`base`.`amount`",
                    "type": "DOUBLE",
                    "aggregated": True,
                }
            }
        )
        vd = ViewDefinition.from_dict(obj)
        rels = vd.column_relationships

        rel = next(iter(rels))
        assert rel.transformation_type == ColumnTransformationType.AGGREGATION
        assert rel.directness == ColumnDirectness.DIRECT

    def test_where_column_is_indirect_filter(self):
        """A WHERE column produces INDIRECT/FILTER."""
        obj = _make_view_dict(
            where_columns={
                "status": {
                    "formattedExpression": "`base`.`status`",
                    "type": "STRING",
                }
            }
        )
        vd = ViewDefinition.from_dict(obj)
        rels = vd.column_relationships

        filter_rels = [
            r for r in rels if r.transformation_type == ColumnTransformationType.FILTER
        ]
        assert len(filter_rels) == 1
        assert filter_rels[0].directness == ColumnDirectness.INDIRECT

    def test_calculated_column_is_transformation(self):
        """A calculated (beast mode) column produces DIRECT/TRANSFORMATION."""
        obj = _make_view_dict(
            calculated_columns={
                "full_name": {
                    "formattedExpression": "CONCAT(`base`.`first`, `base`.`last`)",
                    "type": "STRING",
                }
            }
        )
        vd = ViewDefinition.from_dict(obj)
        rels = vd.column_relationships

        trans_rels = [
            r
            for r in rels
            if r.transformation_type == ColumnTransformationType.TRANSFORMATION
        ]
        assert len(trans_rels) == 1
        assert trans_rels[0].directness == ColumnDirectness.DIRECT
        assert trans_rels[0].expression == "CONCAT(`base`.`first`, `base`.`last`)"

    def test_join_columns_are_indirect(self):
        """Join ON columns produce INDIRECT/JOIN relationships."""
        obj = _make_view_dict(
            joins=[
                {
                    "rightItem": {"name": "`ds-joined`"},
                    "type": "left",
                    "onExpression": {
                        "leftExpression": {"columnName": "`Id`"},
                        "rightExpression": {"columnName": "`Linked Id`"},
                    },
                }
            ]
        )
        vd = ViewDefinition.from_dict(obj)
        rels = vd.column_relationships

        join_rels = [
            r for r in rels if r.transformation_type == ColumnTransformationType.JOIN
        ]
        assert len(join_rels) == 2
        assert all(r.directness == ColumnDirectness.INDIRECT for r in join_rels)

        # One from base side, one from joined side
        base_join = [r for r in join_rels if r.to_entity_id == "ds-base"]
        joined_join = [r for r in join_rels if r.to_entity_id == "ds-joined"]
        assert len(base_join) == 1
        assert len(joined_join) == 1

    def test_column_appears_as_both_identity_and_join(self):
        """A column used in both SELECT and JOIN appears as two relationships."""
        obj = _make_view_dict(
            column_mapping={
                "Id": {
                    "formattedExpression": "`base`.`Id`",
                    "type": "STRING",
                }
            },
            joins=[
                {
                    "rightItem": {"name": "`ds-joined`"},
                    "type": "left",
                    "onExpression": {
                        "leftExpression": {"columnName": "`Id`"},
                        "rightExpression": {"columnName": "`Linked Id`"},
                    },
                }
            ],
        )
        vd = ViewDefinition.from_dict(obj)
        rels = vd.column_relationships

        id_rels = [
            r for r in rels if r.from_column == "Id" and r.to_entity_id == "ds-base"
        ]
        assert len(id_rels) == 2
        types = {r.transformation_type for r in id_rels}
        assert ColumnTransformationType.IDENTITY in types
        assert ColumnTransformationType.JOIN in types

    def test_empty_view_no_relationships(self):
        """A view with no mappings produces no relationships."""
        obj = _make_view_dict(column_mapping={})
        vd = ViewDefinition.from_dict(obj)
        rels = vd.column_relationships
        assert len(rels) == 0

    def test_relationships_are_set(self):
        """column_relationships returns a set (deduplicated)."""
        obj = _make_view_dict()
        vd = ViewDefinition.from_dict(obj)
        assert isinstance(vd.column_relationships, set)
