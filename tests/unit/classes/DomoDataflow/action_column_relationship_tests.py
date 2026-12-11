"""Unit tests for column_relationships property on DomoDataflow action types.

Tests each action type's column_relationships property using synthetic
action dicts that match the Domo API response format.
"""

from domolibrary.classes.DomoDataflow.action.aggregate import (
    DomoDataflow_Action_GroupBy,
    DomoDataflow_Action_WindowAction,
)
from domolibrary.classes.DomoDataflow.action.base import DomoDataflow_Action_Base
from domolibrary.classes.DomoDataflow.action.combine import (
    DomoDataflow_Action_MergeJoin,
    DomoDataflow_Action_SplitJoin,
    DomoDataflow_Action_UnionAll,
)
from domolibrary.classes.DomoDataflow.action.datasets import (
    DomoDataflow_Action_LoadFromVault,
    DomoDataflow_Action_PublishToVault,
)
from domolibrary.classes.DomoDataflow.action.dates_numbers import (
    DomoDataflow_Action_DateCalculator,
    DomoDataflow_Action_NumericCalculator,
)
from domolibrary.classes.DomoDataflow.action.filter import (
    DomoDataflow_Action_Filter,
    DomoDataflow_Action_Unique,
)
from domolibrary.classes.DomoDataflow.action.manager import DomoDataflow_Actions
from domolibrary.classes.DomoDataflow.action.pivot import (
    DomoDataflow_Action_Denormalizer,
    DomoDataflow_Action_Normalizer,
)
from domolibrary.classes.DomoDataflow.action.text import (
    DomoDataflow_Action_ConcatFields,
    DomoDataflow_Action_ReplaceString,
    DomoDataflow_Action_SplitColumn,
    DomoDataflow_Action_TextFormatting,
)
from domolibrary.classes.DomoDataflow.action.utility import (
    DomoDataflow_Action_Constant,
    DomoDataflow_Action_ExpressionEvaluator,
    DomoDataflow_Action_Metadata,
    DomoDataflow_Action_SelectValues,
    DomoDataflow_Action_ValueMapper,
)
from domolibrary.classes.subentity.column_relationship import (
    ColumnDirectness,
    ColumnRelationship,
    ColumnTransformationType,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_action_dict(action_type: str, action_id: str, **overrides) -> dict:
    """Create a minimal action dict for testing."""
    base = {
        "type": action_type,
        "id": action_id,
        "name": f"Test {action_type}",
        "dependsOn": [],
        "gui": {},
        "settings": {},
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Base class
# ---------------------------------------------------------------------------


class TestDomoDataflow_Action_Base:
    def test_base_returns_empty_set(self):
        action = DomoDataflow_Action_Base(id="base-1", action_type="Unknown")
        assert action.column_relationships == set()


# ---------------------------------------------------------------------------
# LoadFromVault
# ---------------------------------------------------------------------------


class TestLoadFromVault:
    def test_no_datasource_returns_empty(self):
        action = DomoDataflow_Action_LoadFromVault.from_dict(
            _make_action_dict("LoadFromVault", "lfv-1")
        )
        assert action.column_relationships == set()

    def test_with_tables_columns(self):
        raw = _make_action_dict(
            "LoadFromVault",
            "lfv-1",
            dataSourceId="ds-abc",
            tables=[
                {
                    "columns": [
                        {"name": "Page ID", "type": "STRING"},
                        {"name": "Title", "type": "STRING"},
                    ]
                }
            ],
        )
        action = DomoDataflow_Action_LoadFromVault.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        for r in rels:
            assert r.from_entity_id == "lfv-1"
            assert r.to_entity_id == "ds-abc"
            assert r.transformation_type == ColumnTransformationType.IDENTITY
            assert r.directness == ColumnDirectness.DIRECT

    def test_with_column_settings_fallback(self):
        raw = _make_action_dict(
            "LoadFromVault",
            "lfv-2",
            dataSourceId="ds-xyz",
            tables=[{}],
            columnSettings={"Col A": {"type": "STRING"}, "Col B": {"type": "INT"}},
        )
        action = DomoDataflow_Action_LoadFromVault.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        col_names = {r.from_column for r in rels}
        assert col_names == {"Col A", "Col B"}


# ---------------------------------------------------------------------------
# Metadata (Alter tile)
# ---------------------------------------------------------------------------


class TestMetadata:
    def test_rename_produces_identity(self):
        raw = _make_action_dict(
            "Metadata",
            "meta-1",
            dependsOn=["lfv-1"],
            fields=[
                {"name": "Page ID", "rename": "Gov_Page ID", "type": "STRING"},
                {"name": "Title", "type": "STRING"},
            ],
        )
        action = DomoDataflow_Action_Metadata.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2

        # Renamed column: from_col = rename, to_col = original name
        renamed = {r for r in rels if r.from_column == "Gov_Page ID"}
        assert len(renamed) == 1
        r = renamed.pop()
        assert r.to_column == "Page ID"
        assert r.transformation_type == ColumnTransformationType.IDENTITY

        # Type-only change: from_col = original name, to_col = original name
        type_only = {r for r in rels if r.from_column == "Title"}
        assert len(type_only) == 1
        r = type_only.pop()
        assert r.to_column == "Title"

    def test_no_depends_on_returns_empty(self):
        raw = _make_action_dict("Metadata", "meta-2", fields=[{"name": "X"}])
        action = DomoDataflow_Action_Metadata.from_dict(raw)
        assert action.column_relationships == set()


# ---------------------------------------------------------------------------
# SelectValues (Select Columns)
# ---------------------------------------------------------------------------


class TestSelectValues:
    def test_included_columns(self):
        raw = _make_action_dict(
            "SelectValues",
            "sel-1",
            dependsOn=["lfv-1"],
            fields=[
                {"name": "Page ID", "rename": None, "remove": False},
                {"name": "Title", "rename": "Page Title", "remove": False},
                {"name": "Secret", "remove": True},
            ],
        )
        action = DomoDataflow_Action_SelectValues.from_dict(raw)
        rels = action.column_relationships
        # 2 relationships (Secret is removed)
        assert len(rels) == 2
        cols = {r.from_column for r in rels}
        assert "Secret" not in cols
        assert "Page Title" in cols
        assert "Page ID" in cols

    def test_rename_mapping(self):
        raw = _make_action_dict(
            "SelectValues",
            "sel-2",
            dependsOn=["lfv-1"],
            fields=[{"name": "Title", "rename": "Page Title", "remove": False}],
        )
        action = DomoDataflow_Action_SelectValues.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 1
        r = next(iter(rels))
        assert r.from_column == "Page Title"
        assert r.to_column == "Title"


# ---------------------------------------------------------------------------
# GroupBy
# ---------------------------------------------------------------------------


class TestGroupBy:
    def test_group_and_aggregate(self):
        raw = _make_action_dict(
            "GroupBy",
            "gb-1",
            dependsOn=["meta-1"],
            groups=[
                {"column": "Page ID"},
                {"column": "Title"},
            ],
            fields=[
                {"name": "Count", "source": "Page ID", "type": "COUNT_ALL"},
                {"name": "Max Date", "source": "Created", "type": "MAX"},
            ],
        )
        action = DomoDataflow_Action_GroupBy.from_dict(raw)
        rels = action.column_relationships

        # 2 group (IDENTITY) + 2 aggregate (AGGREGATION) = 4
        assert len(rels) == 4

        identity = {
            r
            for r in rels
            if r.transformation_type == ColumnTransformationType.IDENTITY
        }
        agg = {
            r
            for r in rels
            if r.transformation_type == ColumnTransformationType.AGGREGATION
        }
        assert len(identity) == 2
        assert len(agg) == 2

        # Check aggregation details
        count_rel = {r for r in agg if r.from_column == "Count"}
        assert len(count_rel) == 1
        r = count_rel.pop()
        assert r.to_column == "Page ID"
        assert r.expression == "COUNT_ALL"


# ---------------------------------------------------------------------------
# Filter
# ---------------------------------------------------------------------------


class TestFilter:
    def test_filter_columns(self):
        raw = _make_action_dict(
            "Filter",
            "filt-1",
            dependsOn=["gb-1"],
            filterList=[
                {"column": "Status", "value": "Active"},
                {"field": "Region", "value": "US"},
            ],
        )
        action = DomoDataflow_Action_Filter.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        for r in rels:
            assert r.transformation_type == ColumnTransformationType.FILTER
            assert r.directness == ColumnDirectness.INDIRECT

        cols = {r.from_column for r in rels}
        assert cols == {"Status", "Region"}


# ---------------------------------------------------------------------------
# SplitJoin
# ---------------------------------------------------------------------------


class TestSplitJoin:
    def test_join_keys(self):
        raw = _make_action_dict(
            "SplitJoin",
            "sj-1",
            dependsOn=["left-1", "right-1"],
            step1="left-1",
            step2="right-1",
            keys1=["Page ID", "Title"],
            keys2=["Page ID"],
            innerTable="Inner",
            leftAntiTable="LeftAnti",
            rightAntiTable="RightAnti",
        )
        action = DomoDataflow_Action_SplitJoin.from_dict(raw)
        rels = action.column_relationships

        # 2 left keys + 1 right key = 3
        assert len(rels) == 3
        for r in rels:
            assert r.transformation_type == ColumnTransformationType.JOIN
            assert r.directness == ColumnDirectness.INDIRECT

        left_rels = {r for r in rels if r.to_entity_id == "left-1"}
        right_rels = {r for r in rels if r.to_entity_id == "right-1"}
        assert len(left_rels) == 2
        assert len(right_rels) == 1


# ---------------------------------------------------------------------------
# MergeJoin
# ---------------------------------------------------------------------------


class TestMergeJoin:
    def test_join_keys(self):
        raw = _make_action_dict(
            "MergeJoin",
            "mj-1",
            dependsOn=["left-1", "right-1"],
            step1="left-1",
            step2="right-1",
            keys1=["User ID"],
            keys2=["User ID"],
            joinType="INNER",
        )
        action = DomoDataflow_Action_MergeJoin.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        for r in rels:
            assert r.transformation_type == ColumnTransformationType.JOIN
            assert r.directness == ColumnDirectness.INDIRECT


# ---------------------------------------------------------------------------
# Unique (Remove Duplicates)
# ---------------------------------------------------------------------------


class TestUnique:
    def test_dedup_columns(self):
        raw = _make_action_dict(
            "Unique",
            "uniq-1",
            dependsOn=["filt-1"],
            fields=[
                {"name": "Page ID"},
                {"name": "Title"},
            ],
        )
        action = DomoDataflow_Action_Unique.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        for r in rels:
            assert r.transformation_type == ColumnTransformationType.GROUP_BY
            assert r.directness == ColumnDirectness.INDIRECT


# ---------------------------------------------------------------------------
# WindowAction (Rank & Window)
# ---------------------------------------------------------------------------


class TestWindowAction:
    def test_partition_order_addition(self):
        raw = _make_action_dict(
            "WindowAction",
            "win-1",
            dependsOn=["gb-1"],
            groupRules=[{"column": "Region"}],
            orderRules=[{"column": "Revenue", "order": "DESC"}],
            additions=[
                {"name": "Rank", "type": "RANK", "source": "Revenue"},
                {"name": "Running Total", "type": "RUNNING_SUM", "source": "Revenue"},
            ],
        )
        action = DomoDataflow_Action_WindowAction.from_dict(raw)
        rels = action.column_relationships

        # 1 partition (WINDOW) + 1 order (SORT) + 2 additions (TRANSFORMATION) = 4
        assert len(rels) == 4

        window = {
            r for r in rels if r.transformation_type == ColumnTransformationType.WINDOW
        }
        sort = {
            r for r in rels if r.transformation_type == ColumnTransformationType.SORT
        }
        transform = {
            r
            for r in rels
            if r.transformation_type == ColumnTransformationType.TRANSFORMATION
        }
        assert len(window) == 1
        assert len(sort) == 1
        assert len(transform) == 2


# ---------------------------------------------------------------------------
# Constant (Add Constants)
# ---------------------------------------------------------------------------


class TestConstant:
    def test_constant_columns(self):
        raw = _make_action_dict(
            "Constant",
            "const-1",
            dependsOn=["lfv-1"],
            fields=[
                {"name": "Source", "value": "Domo", "type": "STRING"},
                {"name": "Batch ID", "value": "42", "type": "INT"},
            ],
        )
        action = DomoDataflow_Action_Constant.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        for r in rels:
            assert r.transformation_type == ColumnTransformationType.TRANSFORMATION
            assert r.to_column is None  # No upstream column
            assert r.directness == ColumnDirectness.DIRECT


# ---------------------------------------------------------------------------
# ExpressionEvaluator (Add Formula / Beast Mode)
# ---------------------------------------------------------------------------


class TestExpressionEvaluator:
    def test_backtick_column_references(self):
        raw = _make_action_dict(
            "ExpressionEvaluator",
            "expr-1",
            dependsOn=["lfv-1"],
            expressions=[
                {
                    "name": "Full Name",
                    "expression": "CONCAT(`First Name`, ' ', `Last Name`)",
                    "type": "STRING",
                },
            ],
        )
        action = DomoDataflow_Action_ExpressionEvaluator.from_dict(raw)
        rels = action.column_relationships
        # Two referenced columns: First Name, Last Name
        assert len(rels) == 2
        for r in rels:
            assert r.from_column == "Full Name"
            assert r.transformation_type == ColumnTransformationType.TRANSFORMATION
            assert r.directness == ColumnDirectness.DIRECT

    def test_no_backtick_references(self):
        raw = _make_action_dict(
            "ExpressionEvaluator",
            "expr-2",
            dependsOn=["lfv-1"],
            expressions=[
                {"name": "Row Number", "expression": "ROW_NUMBER()", "type": "INT"},
            ],
        )
        action = DomoDataflow_Action_ExpressionEvaluator.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 1
        r = next(iter(rels))
        assert r.to_column is None
        assert r.expression == "ROW_NUMBER()"


# ---------------------------------------------------------------------------
# ConcatFields (Combine Columns)
# ---------------------------------------------------------------------------


class TestConcatFields:
    def test_concat(self):
        raw = _make_action_dict(
            "ConcatFields",
            "concat-1",
            dependsOn=["lfv-1"],
            fields=[{"name": "First Name"}, {"name": "Last Name"}],
            separator=" ",
            targetFieldName="Full Name",
        )
        action = DomoDataflow_Action_ConcatFields.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        for r in rels:
            assert r.from_column == "Full Name"
            assert r.transformation_type == ColumnTransformationType.TRANSFORMATION


# ---------------------------------------------------------------------------
# SplitColumn
# ---------------------------------------------------------------------------


class TestSplitColumn:
    def test_split(self):
        raw = _make_action_dict(
            "SplitColumnAction",
            "split-1",
            dependsOn=["lfv-1"],
            sourceColumn="Full Name",
            delimiter=" ",
            additions=[
                {"name": "First Name"},
                {"name": "Last Name"},
            ],
        )
        action = DomoDataflow_Action_SplitColumn.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        for r in rels:
            assert r.to_column == "Full Name"
            assert r.transformation_type == ColumnTransformationType.TRANSFORMATION


# ---------------------------------------------------------------------------
# ReplaceString
# ---------------------------------------------------------------------------


class TestReplaceString:
    def test_replace(self):
        raw = _make_action_dict(
            "ReplaceString",
            "repl-1",
            dependsOn=["lfv-1"],
            fields=[{"name": "Title"}, {"name": "Description"}],
        )
        action = DomoDataflow_Action_ReplaceString.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 2
        for r in rels:
            assert r.transformation_type == ColumnTransformationType.TRANSFORMATION
            assert r.expression == "REPLACE"


# ---------------------------------------------------------------------------
# TextFormatting
# ---------------------------------------------------------------------------


class TestTextFormatting:
    def test_format(self):
        raw = _make_action_dict(
            "TextFormatting",
            "tf-1",
            dependsOn=["lfv-1"],
            fields=[{"name": "Email", "operation": "LOWER"}],
        )
        action = DomoDataflow_Action_TextFormatting.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 1
        r = next(iter(rels))
        assert r.expression == "LOWER"


# ---------------------------------------------------------------------------
# DateCalculator
# ---------------------------------------------------------------------------


class TestDateCalculator:
    def test_date_calc(self):
        raw = _make_action_dict(
            "DateCalculator",
            "date-1",
            dependsOn=["lfv-1"],
            calculations=[
                {"name": "Age", "operation": "DATEDIFF", "valuefield": "Birth Date"},
            ],
        )
        action = DomoDataflow_Action_DateCalculator.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 1
        r = next(iter(rels))
        assert r.from_column == "Age"
        assert r.to_column == "Birth Date"
        assert r.expression == "DATEDIFF"


# ---------------------------------------------------------------------------
# NumericCalculator
# ---------------------------------------------------------------------------


class TestNumericCalculator:
    def test_numeric_calc(self):
        raw = _make_action_dict(
            "NumericCalculator",
            "num-1",
            dependsOn=["lfv-1"],
            calculations=[
                {"name": "Total", "operation": "ADD", "valuefield": "Amount"},
            ],
        )
        action = DomoDataflow_Action_NumericCalculator.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 1
        r = next(iter(rels))
        assert r.from_column == "Total"
        assert r.to_column == "Amount"
        assert r.expression == "ADD"


# ---------------------------------------------------------------------------
# ValueMapper
# ---------------------------------------------------------------------------


class TestValueMapper:
    def test_map_values(self):
        raw = _make_action_dict(
            "ValueMapper",
            "vm-1",
            dependsOn=["lfv-1"],
            fieldToUse="Status",
            targetField="Status Label",
            mappings=[{"source": "1", "target": "Active"}],
        )
        action = DomoDataflow_Action_ValueMapper.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 1
        r = next(iter(rels))
        assert r.from_column == "Status Label"
        assert r.to_column == "Status"
        assert r.expression == "VALUE_MAP"


# ---------------------------------------------------------------------------
# Normalizer (Unpivot)
# ---------------------------------------------------------------------------


class TestNormalizer:
    def test_unpivot(self):
        raw = _make_action_dict(
            "Normalizer",
            "norm-1",
            dependsOn=["lfv-1"],
            fields=[{"name": "Q1"}, {"name": "Q2"}, {"name": "Q3"}],
            typefield="Quarter",
        )
        action = DomoDataflow_Action_Normalizer.from_dict(raw)
        rels = action.column_relationships
        assert len(rels) == 3
        for r in rels:
            assert r.transformation_type == ColumnTransformationType.TRANSFORMATION
            assert r.directness == ColumnDirectness.INDIRECT


# ---------------------------------------------------------------------------
# Denormalizer (Pivot)
# ---------------------------------------------------------------------------


class TestDenormalizer:
    def test_pivot(self):
        raw = _make_action_dict(
            "Denormalizer",
            "denorm-1",
            dependsOn=["lfv-1"],
            keyField="Quarter",
            group=[{"name": "Region"}],
            fields=[{"name": "Q1"}, {"name": "Q2"}],
        )
        action = DomoDataflow_Action_Denormalizer.from_dict(raw)
        rels = action.column_relationships

        # 1 group (IDENTITY) + 1 key (GROUP_BY) + 2 pivot fields (TRANSFORMATION) = 4
        assert len(rels) == 4

        identity = {
            r
            for r in rels
            if r.transformation_type == ColumnTransformationType.IDENTITY
        }
        group_by = {
            r
            for r in rels
            if r.transformation_type == ColumnTransformationType.GROUP_BY
        }
        transform = {
            r
            for r in rels
            if r.transformation_type == ColumnTransformationType.TRANSFORMATION
        }
        assert len(identity) == 1
        assert len(group_by) == 1
        assert len(transform) == 2


# ---------------------------------------------------------------------------
# UnionAll
# ---------------------------------------------------------------------------


class TestUnionAll:
    def test_union_with_columns(self):
        raw = _make_action_dict(
            "UnionAll",
            "union-1",
            dependsOn=["input-1", "input-2"],
            inputs=["input-1", "input-2"],
            tables=[
                {
                    "columns": [
                        {"name": "ID"},
                        {"name": "Name"},
                    ]
                }
            ],
        )
        action = DomoDataflow_Action_UnionAll.from_dict(raw)
        rels = action.column_relationships
        # 2 columns × 2 inputs = 4
        assert len(rels) == 4
        for r in rels:
            assert r.transformation_type == ColumnTransformationType.IDENTITY
            assert r.directness == ColumnDirectness.DIRECT

    def test_union_no_inputs_returns_empty(self):
        raw = _make_action_dict("UnionAll", "union-2", inputs=[])
        action = DomoDataflow_Action_UnionAll.from_dict(raw)
        assert action.column_relationships == set()


# ---------------------------------------------------------------------------
# PublishToVault — output tiles are passthrough, no column relationships
# Future: partition_key would produce INDIRECT/PARTITION relationship
# ---------------------------------------------------------------------------


class TestPublishToVault:
    def test_returns_empty_set(self):
        """PublishToVault is a straight passthrough — no column relationships."""
        raw = _make_action_dict(
            "PublishToVault",
            "pub-1",
            dependsOn=["gb-1"],
            inputs=["gb-1"],
            dataSource={"guid": "ds-output", "name": "Output Dataset"},
        )
        action = DomoDataflow_Action_PublishToVault.from_dict(raw)
        assert action.column_relationships == set()


# ---------------------------------------------------------------------------
# Actions manager aggregate
# ---------------------------------------------------------------------------


class TestDomoDataflow_Actions:
    def test_column_relationships_aggregate(self):
        """Test that Actions.column_relationships aggregates from all actions."""
        from unittest.mock import MagicMock, PropertyMock

        # Create mock actions with known column_relationships
        action1 = MagicMock(spec=DomoDataflow_Action_Base)
        action2 = MagicMock(spec=DomoDataflow_Action_Base)

        type(action1).column_relationships = PropertyMock(
            return_value={
                ColumnRelationship(
                    from_entity_id="a1",
                    from_column="X",
                    to_entity_id="ds-1",
                    to_column="X",
                ),
            }
        )
        type(action2).column_relationships = PropertyMock(
            return_value={
                ColumnRelationship(
                    from_entity_id="a2",
                    from_column="Y",
                    to_entity_id="a1",
                    to_column="X",
                ),
            }
        )

        # Create a minimal Actions manager
        actions_mgr = DomoDataflow_Actions(
            auth=MagicMock(),
            dataflow=MagicMock(),
            dataflow_id="df-1",
            actions=[action1, action2],
        )

        all_rels = actions_mgr.column_relationships
        assert len(all_rels) == 2

    def test_column_relationships_dedupes(self):
        """Duplicate relationships from different actions are deduped in the set."""
        from unittest.mock import MagicMock, PropertyMock

        rel = ColumnRelationship(
            from_entity_id="a1",
            from_column="X",
            to_entity_id="ds-1",
            to_column="X",
        )

        action1 = MagicMock(spec=DomoDataflow_Action_Base)
        action2 = MagicMock(spec=DomoDataflow_Action_Base)
        type(action1).column_relationships = PropertyMock(return_value={rel})
        type(action2).column_relationships = PropertyMock(return_value={rel})

        actions_mgr = DomoDataflow_Actions(
            auth=MagicMock(),
            dataflow=MagicMock(),
            dataflow_id="df-1",
            actions=[action1, action2],
        )

        all_rels = actions_mgr.column_relationships
        assert len(all_rels) == 1  # Deduped
