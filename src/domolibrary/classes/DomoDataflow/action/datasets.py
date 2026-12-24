"""
DomoDataflow Dataset Actions

Input/Output actions for loading and publishing data in Magic ETL v2.
These correspond to the "DataSets" category in the Domo ETL UI sidebar.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from ....utils import DictDot as util_dd
from ...subentity.column_relationship import (
    ColumnDirectness,
    ColumnRelationship,
    ColumnTransformationType,
)
from .base import DomoDataflow_Action_Base, register_action_type

__all__ = [
    "DomoDataflow_Action_GenerateTable",
    "DomoDataflow_Action_LoadFromVault",
    "DomoDataflow_Action_PublishToVault",
    "DomoDataflow_Action_PublishToWriteback",
]


@register_action_type("LoadFromVault", category="datasets")
@dataclass
class DomoDataflow_Action_LoadFromVault(DomoDataflow_Action_Base):
    """Input action - loads data from a Domo dataset.

    Attributes:
        datasource_id: The ID of the source dataset
        execute_flow_when_updated: Trigger dataflow on dataset update
        only_load_new_versions: Only load data when dataset has new data
    """

    datasource_id: str = None
    execute_flow_when_updated: bool = False
    only_load_new_versions: bool = False
    column_settings: dict = None
    tables: list[dict] = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.datasource_id = dd.dataSourceId
        self.execute_flow_when_updated = dd.executeFlowWhenUpdated or False
        self.only_load_new_versions = dd.onlyLoadNewVersions or False
        self.column_settings = dd.columnSettings
        self.tables = dd.tables

        if not self.name and dd.dataSource:
            self.name = dd.dataSource.get("name")

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """IDENTITY relationships from source dataset columns to this tile's output.

        LoadFromVault is a passthrough — every column from the source dataset
        appears in the output unchanged.
        """
        if not self.datasource_id:
            return set()

        # Extract column names from tables[0].columns if available
        columns: list[str] = []
        if self.tables and self.tables[0]:
            for col in self.tables[0].get("columns") or []:
                if col and col.get("name"):
                    columns.append(col.get("name"))

        # Fallback: column_settings keys
        if not columns and self.column_settings:
            cs = self.column_settings
            columns = (
                list(cs.to_dict().keys()) if hasattr(cs, "to_dict") else list(cs.keys())
            )

        return {
            ColumnRelationship(
                from_entity_id=self.id,
                from_column=col,
                to_entity_id=self.datasource_id,
                to_column=col,
                transformation_type=ColumnTransformationType.IDENTITY,
                directness=ColumnDirectness.DIRECT,
                process_id=self.id,
            )
            for col in columns
        }


@dataclass
class _PublishBase(DomoDataflow_Action_Base):
    """Shared fields for all Publish-style output actions.

    Subclasses: PublishToVault, PublishToWriteback.
    """

    data_source: dict = None
    version_chain_type: str = None
    partitioned: bool = False
    partition_key: str | None = None  # column name used as partition key
    schema_source: str = None
    inputs: list[str] = field(default=None)
    tables: list[dict] = None

    @property
    def output_dataset_id(self) -> str | None:
        if self.data_source:
            return self.data_source.get("guid")
        return None

    @property
    def output_dataset_name(self) -> str | None:
        if self.data_source:
            return self.data_source.get("name")
        return self.name

    def _extract_publish_fields(self, dd: util_dd.DictDot) -> None:
        self.data_source = dd.dataSource
        self.version_chain_type = dd.versionChainType
        self.partitioned = dd.partitioned or False
        self.partition_key = dd.partitionKey or dd.partitionColumn or None
        self.schema_source = dd.schemaSource
        self.inputs = dd.inputs or []
        self.tables = dd.tables

        if not self.name and dd.dataSource:
            self.name = dd.dataSource.get("name")

    def to_action_dict(
        self,
        upstream_id: str,
        output_name: str,
        *,
        partitioned: bool = False,
        partition_key: str | None = None,
        version_chain_type: str = "REPLACE",
        x: int = 0,
        y: int = 0,
    ) -> dict:
        """Build a new raw action dict for this action type.

        Args:
            upstream_id: ID of the action that feeds into this output
            output_name: Name for the output dataset
            partitioned: Whether to enable partition mode
            partition_key: Column name to partition on (required when partitioned=True)
            version_chain_type: "REPLACE" or "APPEND"
            x, y: Canvas position (use Definition.next_free_position() to avoid overlaps)

        Returns:
            Raw action dict suitable for appending to definition["actions"]
        """
        if partitioned and not partition_key:
            raise ValueError("partition_key is required when partitioned=True")

        action_id = f"{self.action_type}-{uuid.uuid4()}"
        d = {
            "type": self.action_type,
            "id": action_id,
            "name": output_name,
            "dependsOn": [upstream_id],
            "settings": {"preferredDatabaseEntityType": "TEMP_VIEW"},
            "gui": {
                "x": x,
                "y": y,
                "color": None,
                "colorSource": None,
                "sampleJson": None,
            },
            "inputs": [upstream_id],
            "dataSource": {"type": "DataFlow", "name": output_name, "cloudId": "domo"},
            "versionChainType": version_chain_type,
            "schemaSource": "DATAFLOW",
            "partitioned": partitioned,
            "tables": [{}],
        }
        if partitioned and partition_key:
            d["partitionKey"] = partition_key
        return d


@register_action_type("PublishToVault", category="datasets")
@dataclass
class DomoDataflow_Action_PublishToVault(_PublishBase):
    """Output action - writes data to a Domo dataset.

    Attributes:
        data_source: Output dataset configuration
        version_chain_type: How to handle versions (REPLACE, APPEND, etc.)
        partitioned: Whether the output is partitioned
        partition_key: Column name used as the partition key (required when partitioned)
    """

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self._extract_publish_fields(dd)


@register_action_type("PublishToWriteback", category="datasets")
@dataclass
class DomoDataflow_Action_PublishToWriteback(_PublishBase):
    """Publish to Writeback action - writes data to external systems.

    Similar to PublishToVault but for external destinations (Snowflake, etc.).

    Attributes:
        writeback_info: Writeback-specific configuration (connection, table, etc.)
    """

    writeback_info: dict = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self._extract_publish_fields(dd)
        self.writeback_info = dd.writebackInfo


@register_action_type("GenerateTableAction", category="datasets")
@dataclass
class DomoDataflow_Action_GenerateTable(DomoDataflow_Action_Base):
    """Generate table action for creating data programmatically."""

    fields: list[dict] = None
    row_count: int = None

    def _extract_fields(self, dd: util_dd.DictDot) -> None:
        self.fields = dd.fields
        self.row_count = dd.rowCount
