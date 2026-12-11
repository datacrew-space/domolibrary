"""Typed classes for Domo data-model (semantic model) definitions.

Models the /api/query/v1/datasources/{id}/schema/indexed API response for a
``data-model`` datasource as structured dataclasses with ``from_dict``
classmethods.

A data model's definition lives under the response ``model`` key (NOT
``viewTemplate`` — that is a dataset-view concept). Its two foundational
pieces are:

    model.objects        -> the tables (source datasets) participating
    model.relationships  -> the JOIN criteria between those tables

Column detail comes from ``tables[0].modeledColumns``.

Structure:
    DataModelTemplate
    ├── objects: dict[str, DataModelObject]    # table alias -> source dataset
    │   └── DataModelObject
    │       ├── name, object_type, datasource_id
    │       ├── include, exclude
    │       └── columns: list[DataModelColumn]
    ├── relationships: list[DataModelRelationship]  # the JOINs
    │   └── DataModelRelationship
    │       ├── left, right                    # object names
    │       ├── cardinality, join_type, primary
    │       ├── left_keys, right_keys          # column names (backtick-stripped)
    └── convenience: source_dataset_ids, tables, datasource_id_by_object

This is intentionally separate from ``ViewDefinition`` (dataset-view's
``viewTemplate``): a data model and a dataset view are foundationally
different definition formats, so they get independent parsers.
"""

from __future__ import annotations

__all__ = [
    "DataModelColumn",
    "DataModelObject",
    "DataModelRelationship",
    "DataModelTemplate",
]

from dataclasses import dataclass, field
from typing import Any


def _strip_backticks(value: str | None) -> str | None:
    """Strip surrounding backticks from a Domo identifier (e.g. ``User ID``)."""
    if value is None:
        return None
    return value.strip("`")


# ---------------------------------------------------------------------------
# DataModelColumn — a modeled column contributed by a source dataset
# ---------------------------------------------------------------------------


@dataclass
class DataModelColumn:
    """A column exposed by a data-model object (from tables[0].modeledColumns).

    Attributes:
        name: Column display name
        id: Column ID (usually same as name)
        type: Data type (e.g., "STRING", "DOUBLE", "DATE")
        visible: Whether the column is visible in the model output
        order: Column order
        reference_data_source_id: The source dataset the column comes from
    """

    name: str = ""
    id: str = ""
    type: str | None = None
    visible: bool = True
    order: int = 0
    reference_data_source_id: str | None = None

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> DataModelColumn:
        return cls(
            name=obj.get("name", ""),
            id=obj.get("id", ""),
            type=obj.get("type"),
            visible=obj.get("visible", True),
            order=obj.get("order", 0),
            reference_data_source_id=obj.get("referenceDataSourceId"),
        )


# ---------------------------------------------------------------------------
# DataModelObject — a table (source dataset) in the model
# ---------------------------------------------------------------------------


@dataclass
class DataModelObject:
    """A table participating in a data model (from model.objects).

    Attributes:
        name: The object's name/alias within the model (the objects key)
        object_type: The object type (e.g., "DATASET")
        datasource_id: The underlying source dataset ID
        include: Explicitly included column names (empty = all)
        exclude: Explicitly excluded column names
        columns: Modeled columns contributed by this object
    """

    name: str = ""
    object_type: str | None = None
    datasource_id: str = ""
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    columns: list[DataModelColumn] = field(default_factory=list)
    cloud_id: str = "domo"
    is_new: bool = False

    @classmethod
    def from_dict(
        cls,
        name: str,
        obj: dict[str, Any],
        columns: list[DataModelColumn] | None = None,
    ) -> DataModelObject:
        return cls(
            name=name,
            object_type=obj.get("type"),
            datasource_id=obj.get("datasource", ""),
            include=list(obj.get("include") or []),
            exclude=list(obj.get("exclude") or []),
            columns=columns or [],
            cloud_id=obj.get("cloudId", "domo"),
            is_new=obj.get("isNew", False),
        )

    def to_schema(self) -> dict[str, Any]:
        """Serialize to the ``objects`` entry shape expected by the model PUT."""
        return {
            "type": self.object_type or "DATASET",
            "datasource": self.datasource_id,
            "include": list(self.include),
            "exclude": list(self.exclude),
            "isNew": self.is_new,
            "cloudId": self.cloud_id,
        }


# ---------------------------------------------------------------------------
# DataModelRelationship — a JOIN between two model objects
# ---------------------------------------------------------------------------


@dataclass
class DataModelRelationship:
    """A relationship (JOIN) between two objects in a data model.

    Attributes:
        left: Name of the left object (the "one" side for one_to_many)
        right: Name of the right object (the "many" side for one_to_many)
        cardinality: Relationship cardinality (e.g., "one_to_many")
        join_type: SQL join type (e.g., "INNER", "LEFT")
        primary: Whether this is the model's primary relationship
        left_keys: Left-side join column names (backtick-stripped)
        right_keys: Right-side join column names (backtick-stripped)
        alias: Optional alias for the relationship. The Domo API requires a
            non-null alias for non-primary relationships, but the validation
            is buggy — it rejects all string values. The workaround is to
            set ``primary=True`` for all relationships. This field is stored
            for round-trip fidelity but defaults to ``None`` (matching the
            GET response, which omits it).
    """

    left: str = ""
    right: str = ""
    cardinality: str | None = None
    join_type: str | None = None
    primary: bool = False
    left_keys: list[str] = field(default_factory=list)
    right_keys: list[str] = field(default_factory=list)
    alias: str | None = None

    @staticmethod
    def _keys(key_ls: list[dict[str, Any]] | None) -> list[str]:
        return [
            _strip_backticks(k.get("columnName")) or ""
            for k in (key_ls or [])
            if k.get("columnName")
        ]

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> DataModelRelationship:
        return cls(
            left=obj.get("left", ""),
            right=obj.get("right", ""),
            cardinality=obj.get("cardinality"),
            join_type=obj.get("joinType"),
            primary=obj.get("primary", False),
            left_keys=cls._keys(obj.get("leftKeys")),
            right_keys=cls._keys(obj.get("rightKeys")),
            alias=obj.get("alias"),
        )

    @staticmethod
    def _key_objs(keys: list[str]) -> list[dict[str, Any]]:
        return [{"@type": "COLUMN", "v": 1, "columnName": k} for k in keys]

    def to_schema(self) -> dict[str, Any]:
        """Serialize to the ``relationships`` entry shape expected by the PUT.

        Column names are emitted un-backticked (the PUT format), matching how
        ``from_dict`` strips them on read.

        Note: The Domo API has a validation bug where non-primary relationships
        require a non-null ``alias`` field, but rejects all string values for it.
        The workaround is to set ``primary=True`` for all relationships. This
        method preserves the ``alias`` value for round-trip fidelity.
        """
        return {
            "left": self.left,
            "right": self.right,
            "cardinality": self.cardinality,
            "leftKeys": self._key_objs(self.left_keys),
            "rightKeys": self._key_objs(self.right_keys),
            "joinType": self.join_type,
            "primary": self.primary,
            "alias": self.alias,
        }


# ---------------------------------------------------------------------------
# DataModelTemplate — top-level container
# ---------------------------------------------------------------------------


@dataclass
class DataModelTemplate:
    """Typed representation of a Domo data model's definition.

    Provides structured access to the model's tables (objects) and the
    JOIN criteria (relationships) between them.

    Usage:
        dm = DataModelTemplate.from_dict(api_response)
        dm.tables                     # list[DataModelObject]
        dm.relationships              # list[DataModelRelationship]
        dm.source_dataset_ids         # set[str]
        dm.datasource_id_by_object    # dict[object_name -> dataset_id]
    """

    name: str = ""
    data_source_id: str = ""
    version_id: str = ""
    objects: dict[str, DataModelObject] = field(default_factory=dict)
    relationships: list[DataModelRelationship] = field(default_factory=list)

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> DataModelTemplate:
        model = obj.get("model") or {}

        # Columns are keyed by object name under tables[0].modeledColumns.columns
        tables = obj.get("tables") or []
        modeled = tables[0].get("modeledColumns", {}) if tables else {}
        columns_by_object = modeled.get("columns", {}) or {}

        objects: dict[str, DataModelObject] = {}
        for obj_name, obj_def in (model.get("objects") or {}).items():
            cols = [
                DataModelColumn.from_dict(c)
                for c in columns_by_object.get(obj_name, [])
            ]
            objects[obj_name] = DataModelObject.from_dict(
                name=obj_name, obj=obj_def, columns=cols
            )

        relationships = [
            DataModelRelationship.from_dict(r)
            for r in (model.get("relationships") or [])
        ]

        return cls(
            name=obj.get("name", ""),
            data_source_id=obj.get("dataSourceId", ""),
            version_id=str(obj.get("versionId", "")),
            objects=objects,
            relationships=relationships,
        )

    def to_schema(self) -> dict[str, Any]:
        """Serialize back to the ``schema`` payload for the model PUT.

        Produces ``{"objects": {...}, "relationships": [...]}`` — the shape the
        ``PUT /api/query/v1/semantic-models/{id}`` endpoint expects. This is a
        lossless round-trip of the tables + JOIN criteria (the model's editable
        definition).
        """
        return {
            "objects": {name: obj.to_schema() for name, obj in self.objects.items()},
            "relationships": [rel.to_schema() for rel in self.relationships],
        }

    # ---- Convenience properties ----

    @property
    def tables(self) -> list[DataModelObject]:
        """The model's tables (source-dataset objects)."""
        return list(self.objects.values())

    @property
    def source_dataset_ids(self) -> set[str]:
        """Set of underlying source dataset IDs this model depends on."""
        return {o.datasource_id for o in self.objects.values() if o.datasource_id}

    @property
    def datasource_id_by_object(self) -> dict[str, str]:
        """Map of object name -> underlying source dataset ID."""
        return {
            name: o.datasource_id for name, o in self.objects.items() if o.datasource_id
        }

    @property
    def primary_relationship(self) -> DataModelRelationship | None:
        """The model's primary relationship, if one is flagged."""
        for rel in self.relationships:
            if rel.primary:
                return rel
        return None

    def used_columns_by_dataset(self) -> dict[str, set[str]]:
        """Map of source dataset ID -> set of column names exposed by the model.

        Includes modeled columns and relationship join keys.
        """
        result: dict[str, set[str]] = {}
        for obj in self.objects.values():
            for col in obj.columns:
                ds_id = col.reference_data_source_id or obj.datasource_id
                if ds_id and col.name:
                    result.setdefault(ds_id, set()).add(col.name)

        for rel in self.relationships:
            left_id = self.datasource_id_by_object.get(rel.left)
            right_id = self.datasource_id_by_object.get(rel.right)
            if left_id:
                result.setdefault(left_id, set()).update(rel.left_keys)
            if right_id:
                result.setdefault(right_id, set()).update(rel.right_keys)

        return result
