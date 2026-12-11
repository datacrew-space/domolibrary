"""
DomoDataflow Utility Actions

General utility actions for data transformation in Magic ETL v2.
These correspond to the "Utility" category in the Domo ETL UI sidebar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import sqlglot
import sqlglot.expressions as sqlexp

from ....utils import DictDot as util_dd
from ....utils.logging.colored_logger import get_colored_logger
from ...subentity.column_relationship import (
    ColumnDirectness,
    ColumnRelationship,
    ColumnTransformationType,
)
from .base import DomoDataflow_Action_Base, register_action_type

logger = get_colored_logger()

__all__ = [
    "DomoDataflow_Action_Constant",
    "DomoDataflow_Action_ExpressionEvaluator",
    "DomoDataflow_Action_Metadata",
    "DomoDataflow_Action_SQL",
    "DomoDataflow_Action_SelectValues",
    "DomoDataflow_Action_SetValueField",
    "DomoDataflow_Action_ValueMapper",
]


@register_action_type("SQL", category="utility")
@dataclass
class DomoDataflow_Action_SQL(DomoDataflow_Action_Base):
    """SQL transform action - executes SQL statements.

    Attributes:
        statements: List of SQL statements to execute
        sql_dialect: SQL dialect (e.g., "MAGIC")

    Example:
        >>> sql_action = dataflow.get_action_objects("SQL")[0]
        >>> sql_action.sql = "SELECT * FROM `Input` LIMIT 10"
        >>> dataflow = await dataflow.update_action(sql_action.name, sql_action.raw)
    """

    statements: list[str] = None
    sql_dialect: str = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.statements = dd.statements or []
        if dd.settings:
            self.sql_dialect = dd.settings.get("sqlDialect")

    @property
    def sql(self) -> str | None:
        """Get or set the first SQL statement (convenience property).

        Getting returns the first statement or None.
        Setting updates both self.statements and self.raw.
        """
        if self.statements:
            return self.statements[0]
        return None

    @sql.setter
    def sql(self, value: str | list[str]) -> None:
        """Set SQL statement(s), updating both statements and raw."""
        if isinstance(value, str):
            self.statements = [value]
        else:
            self.statements = list(value)

        # Keep raw in sync
        if self.raw is not None:
            self.raw["statements"] = self.statements

    def extract_tables_and_fields(self) -> dict[str, list[str]]:
        """Parse referenced tables and fields from all SQL statements.

        Uses sqlglot to extract table and column references.
        SELECT * yields no explicit field names; * is excluded.

        Returns:
            {"tables": sorted list of table names,
             "fields": sorted list of column names (empty for SELECT *)}
        """
        tables: set[str] = set()
        fields: set[str] = set()

        for stmt in self.statements or []:
            try:
                tree = sqlglot.parse_one(stmt, dialect="spark")
            except sqlglot.errors.SqlglotError as e:
                # The parser message quotes the SQL, so only the type is logged.
                logger.warning_sync(f"SQL statement not parsed: {type(e).__name__}")
                continue
            tables.update(t.name for t in tree.find_all(sqlexp.Table) if t.name)
            fields.update(
                c.name for c in tree.find_all(sqlexp.Column) if c.name and c.name != "*"
            )

        return {"tables": sorted(tables), "fields": sorted(fields)}


@register_action_type("SelectValues", category="utility")
@dataclass
class DomoDataflow_Action_SelectValues(DomoDataflow_Action_Base):
    """Select Values action - selects/renames/reorders columns.

    Also known as "Select Columns" in the Magic ETL UI.

    Attributes:
        fields: List of field configurations (name, rename, include/exclude)

    Example:
        >>> select_action = dataflow.get_action_objects("SelectValues")[0]
        >>> for field in select_action.fields:
        ...     print(f"{field.get('name')} -> {field.get('rename', field.get('name'))}")
    """

    fields: list[dict] = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.fields = dd.fields or []
        self.input = dd.input
        self.tables = dd.tables

    @property
    def column_names(self) -> list[str]:
        """Get list of selected column names."""
        if not self.fields:
            return []
        return [f.get("name") for f in self.fields if f.get("name")]

    @property
    def renamed_columns(self) -> dict[str, str]:
        """Get mapping of original name -> renamed name for renamed columns."""
        if not self.fields:
            return {}
        return {
            f.get("name"): f.get("rename")
            for f in self.fields
            if f.get("rename") and f.get("name") != f.get("rename")
        }

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """IDENTITY relationships for SelectValues (Select Columns) tile.

        SelectValues explicitly lists columns to include. Each field maps
        from the output column name (rename if present, else original name)
        to the input column name (original name).

        Fields with remove=True are excluded from the output.
        """
        if not self.fields or not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        rels: set[ColumnRelationship] = set()

        for f in self.fields:
            if not f:
                continue
            # Skip removed columns
            if f.get("remove"):
                continue
            from_col = f.get("rename") or f.get("name")
            to_col = f.get("name")
            if not from_col or not to_col:
                continue

            rels.add(
                ColumnRelationship(
                    from_entity_id=self.id,
                    from_column=from_col,
                    to_entity_id=upstream_id,
                    to_column=to_col,
                    transformation_type=ColumnTransformationType.IDENTITY,
                    directness=ColumnDirectness.DIRECT,
                    process_id=self.id,
                )
            )

        return rels

    def convert_to_metadata(
        self,
        type_overrides: dict[str, str] | None = None,
    ) -> None:
        """Convert this SelectValues action into a Metadata action in-place.

        Metadata (Alter) tiles automatically pass through columns that are
        not explicitly listed, so only fields that actually rename or change
        type need to be kept in the explicit list.

        **Join safety**: When the output feeds into a Join or SplitJoin,
        mismatched types on join keys cause silent wrong results.  Use
        *type_overrides* to explicitly pin the type of join columns so the
        assumption either holds or fails hard::

            select_action.convert_to_metadata(
                type_overrides={"Page ID": "STRING"}
            )

        Mutates ``self.raw["type"]`` to ``"Metadata"``, applies any
        *type_overrides*, and filters ``self.raw["fields"]`` to only those
        with a ``rename`` or ``type`` key.  Also updates ``self.action_type``
        and ``self.fields`` on the typed object.

        Args:
            type_overrides: Mapping of field ``name`` → explicit Domo type
                string (e.g. ``"STRING"``, ``"INT"``, ``"DOUBLE"``).
                Applied **before** the filter so overridden fields are always
                kept even if they have no rename.

        Raises:
            RuntimeError: If ``self.raw`` is None.

        Example::

            select_action.convert_to_metadata()
            select_action.convert_to_metadata(
                type_overrides={"Page ID": "STRING", "User ID": "INT"}
            )
        """
        if self.raw is None:
            raise RuntimeError(
                "Cannot convert: action has no raw dict (was it created from_dict?)"
            )

        # Apply explicit type overrides before filtering
        if type_overrides:
            for f in self.raw.get("fields") or []:
                if f.get("name") in type_overrides:
                    f["type"] = type_overrides[f["name"]]

        self.raw["type"] = "Metadata"
        self.raw["fields"] = [
            f
            for f in (self.raw.get("fields") or [])
            if f.get("rename") or f.get("type")
        ]
        self.action_type = "Metadata"
        self.fields = self.raw["fields"]


@register_action_type("Constant", category="utility")
@dataclass
class DomoDataflow_Action_Constant(DomoDataflow_Action_Base):
    """Constant action - adds constant value columns.

    Also known as "Add Constants" in the Magic ETL UI.

    Attributes:
        fields: List of constant field definitions with name, type, and value

    Example:
        >>> constant_action = dataflow.get_action_objects("Constant")[0]
        >>> for field in constant_action.fields:
        ...     print(f"{field.get('name')}: {field.get('value')}")
    """

    fields: list[dict] = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.fields = dd.fields or []
        self.input = dd.input
        self.tables = dd.tables

    @property
    def constants(self) -> dict[str, Any]:
        """Get mapping of constant name -> value."""
        if not self.fields:
            return {}
        return {f.get("name"): f.get("value") for f in self.fields if f.get("name")}

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """Column relationships for Constant (Add Constants) tile.

        Constants produce new columns with no upstream column source.
        We record them as DIRECT/TRANSFORMATION with to_column=None.
        """
        if not self.fields or not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        rels: set[ColumnRelationship] = set()

        for f in self.fields:
            if not f:
                continue
            out_col = f.get("name")
            if out_col:
                rels.add(
                    ColumnRelationship(
                        from_entity_id=self.id,
                        from_column=out_col,
                        to_entity_id=upstream_id,
                        to_column=None,
                        transformation_type=ColumnTransformationType.TRANSFORMATION,
                        directness=ColumnDirectness.DIRECT,
                        process_id=self.id,
                        expression=f"CONSTANT({f.get('value')})",
                    )
                )

        return rels


@register_action_type("ExpressionEvaluator", category="utility")
@dataclass
class DomoDataflow_Action_ExpressionEvaluator(DomoDataflow_Action_Base):
    """Expression Evaluator action - creates calculated columns using formulas.

    Also known as "Add Formula" or "Beast Mode" in the Magic ETL UI.

    Attributes:
        expressions: List of expression definitions with name, expression, and type

    Example:
        >>> formula_action = dataflow.get_action_objects("ExpressionEvaluator")[0]
        >>> for expr in formula_action.expressions:
        ...     print(f"{expr.get('name')}: {expr.get('expression')}")
    """

    expressions: list[dict] = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.expressions = dd.expressions or []
        self.input = dd.input
        self.tables = dd.tables

    @property
    def formulas(self) -> dict[str, str]:
        """Get mapping of formula name -> expression."""
        if not self.expressions:
            return {}
        return {
            e.get("name"): e.get("expression")
            for e in self.expressions
            if e.get("name") and e.get("expression")
        }

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """Column relationships for ExpressionEvaluator (Add Formula) tile.

        Each expression produces a new output column. The expression string
        may reference multiple input columns. We capture the formula as the
        expression and mark it as DIRECT/TRANSFORMATION.
        """
        if not self.expressions or not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        rels: set[ColumnRelationship] = set()

        for expr in self.expressions:
            if not expr:
                continue
            out_col = expr.get("name")
            expression_str = expr.get("expression")
            if not out_col:
                continue

            # Try to extract referenced columns from the expression
            # Simple approach: look for column references in backticks
            referenced_cols = re.findall(r"`([^`]+)`", expression_str or "")

            if referenced_cols:
                for ref_col in referenced_cols:
                    rels.add(
                        ColumnRelationship(
                            from_entity_id=self.id,
                            from_column=out_col,
                            to_entity_id=upstream_id,
                            to_column=ref_col,
                            transformation_type=ColumnTransformationType.TRANSFORMATION,
                            directness=ColumnDirectness.DIRECT,
                            process_id=self.id,
                            expression=expression_str,
                        )
                    )
            else:
                # No backtick references found — still record the formula
                rels.add(
                    ColumnRelationship(
                        from_entity_id=self.id,
                        from_column=out_col,
                        to_entity_id=upstream_id,
                        to_column=None,
                        transformation_type=ColumnTransformationType.TRANSFORMATION,
                        directness=ColumnDirectness.DIRECT,
                        process_id=self.id,
                        expression=expression_str,
                    )
                )

        return rels


@register_action_type("Metadata", category="utility")
@dataclass
class DomoDataflow_Action_Metadata(DomoDataflow_Action_Base):
    """Metadata action - modifies column metadata (rename, type change).

    Also known as "Set Column Type" or "Rename Columns" in the Magic ETL UI.

    Attributes:
        fields: List of field metadata modifications

    Example:
        >>> metadata_action = dataflow.get_action_objects("Metadata")[0]
        >>> for field in metadata_action.fields:
        ...     print(f"{field.get('name')}: {field.get('type')}")
    """

    fields: list[dict] = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.fields = dd.fields or []
        self.input = dd.input
        self.tables = dd.tables

    @property
    def type_changes(self) -> dict[str, str]:
        """Get mapping of column -> new type."""
        if not self.fields:
            return {}
        return {f.get("name"): f.get("type") for f in self.fields if f.get("type")}

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """IDENTITY relationships for Metadata (Alter) tile.

        Metadata tiles rename columns and change types. Each field maps
        from the output column name (rename if present, else original name)
        to the input column name (original name).

        Columns NOT listed in fields are implicitly passed through (Metadata
        is an "Alter" tile — it only modifies what's explicitly listed).
        """
        if not self.fields or not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        rels: set[ColumnRelationship] = set()

        for f in self.fields:
            if not f:
                continue
            from_col = f.get("rename") or f.get("name")
            to_col = f.get("name")
            if not from_col or not to_col:
                continue

            # If rename differs from original, it's still IDENTITY (passthrough)
            # but the column name changes
            rels.add(
                ColumnRelationship(
                    from_entity_id=self.id,
                    from_column=from_col,
                    to_entity_id=upstream_id,
                    to_column=to_col,
                    transformation_type=ColumnTransformationType.IDENTITY,
                    directness=ColumnDirectness.DIRECT,
                    process_id=self.id,
                )
            )

        return rels


@register_action_type("ValueMapper", category="utility")
@dataclass
class DomoDataflow_Action_ValueMapper(DomoDataflow_Action_Base):
    """Value Mapper action - maps values from one set to another.

    Also known as "Map Values" in the Magic ETL UI.

    Attributes:
        field_to_use: Source column to map from
        target_field: Target column name
        mappings: List of value mappings
        unmapped_behavior: What to do with unmapped values

    Example:
        >>> mapper_action = dataflow.get_action_objects("ValueMapper")[0]
        >>> print(f"Mapping {mapper_action.field_to_use} -> {mapper_action.target_field}")
    """

    field_to_use: str = None
    target_field: str = None
    target_type: str = None
    mappings: list[dict] = None
    unmapped_behavior: str = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.field_to_use = dd.fieldToUse
        self.target_field = dd.targetField
        self.target_type = dd.targetType
        self.mappings = dd.mappings or []
        self.unmapped_behavior = dd.unmappedBehavior
        self.input = dd.input
        self.tables = dd.tables

    @property
    def value_map(self) -> dict[Any, Any]:
        """Get mapping of source value -> target value."""
        if not self.mappings:
            return {}
        return {
            m.get("source"): m.get("target")
            for m in self.mappings
            if m.get("source") is not None and m.get("target") is not None
        }

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """Column relationships for ValueMapper (Map Values) tile.

        Maps values from source column to target column.
        """
        if not self.field_to_use or not self.depends_on:
            return set()

        upstream_id = self.depends_on[0]
        target = self.target_field or self.field_to_use
        rels: set[ColumnRelationship] = set()

        rels.add(
            ColumnRelationship(
                from_entity_id=self.id,
                from_column=target,
                to_entity_id=upstream_id,
                to_column=self.field_to_use,
                transformation_type=ColumnTransformationType.TRANSFORMATION,
                directness=ColumnDirectness.DIRECT,
                process_id=self.id,
                expression="VALUE_MAP",
            )
        )

        return rels


@register_action_type("SetValueField", category="utility")
@dataclass
class DomoDataflow_Action_SetValueField(DomoDataflow_Action_Base):
    """Set Value Field action - sets or updates field values.

    Attributes:
        fields: List of field value settings

    Example:
        >>> setvalue_action = dataflow.get_action_objects("SetValueField")[0]
        >>> for field in setvalue_action.fields:
        ...     print(f"{field.get('name')}: {field.get('value')}")
    """

    fields: list[dict] = None
    input: str = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.fields = dd.fields or []
        self.input = dd.input
        self.tables = dd.tables
