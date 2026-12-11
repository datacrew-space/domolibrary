"""
Subentity Package - Unified Relationship Management and Entity Control

This package provides subentities and relationship management systems for Domo objects.
Legacy access/membership models have been removed in favor of the Relationships system.
"""

from __future__ import annotations


from importlib import import_module

_EXPORTS: dict[str, tuple[str, str]] = {
    # Unified relationship system
    "EntityType": (".Relationships", "EntityType"),
    "RelationshipType": (".Relationships", "RelationshipType"),
    "Relationship": (".Relationships", "Relationship"),
    "RelationshipSummary": (".Relationships", "RelationshipSummary"),
    "DomoRelationshipController": (".Relationships", "DomoRelationshipController"),
    "DomoRelationshipManager": (".Relationships", "DomoRelationshipManager"),
    "DomoAccessRelationshipController": (
        ".Relationships",
        "DomoAccessRelationshipController",
    ),
    "DomoMembershipRelationshipController": (
        ".Relationships",
        "DomoMembershipRelationshipController",
    ),
    # Other subentities
    "DomoCertification": (".certification", "DomoCertification"),
    "DomoLineage": (".lineage", "DomoLineage"),
    "DomoSchedule_Base": (".schedule", "DomoSchedule_Base"),
    "DomoTags": (".tags", "DomoTags"),
    # Lineage utilities and helpers
    "DomoLineage_Link": (".lineage", "DomoLineage_Link"),
    "register_lineage": (".lineage", "register_lineage"),
    "register_lineage_type": (".lineage", "register_lineage_type"),
    "get_lineage_type": (".lineage", "get_lineage_type"),
    "register_lineage_link": (".lineage", "register_lineage_link"),
    "FederationContext": (".lineage", "FederationContext"),
    "PublishResolver": (".lineage", "PublishResolver"),
    "FederatedLineageAuthRequiredError": (
        ".lineage",
        "FederatedLineageAuthRequiredError",
    ),
    # Column-level lineage
    "ColumnRelationship": (".column_relationship", "ColumnRelationship"),
    "ColumnTransformationType": (".column_relationship", "ColumnTransformationType"),
    "ColumnDirectness": (".column_relationship", "ColumnDirectness"),
    # Trigger system
    "DomoTrigger": (".trigger", "DomoTrigger"),
    "DomoTriggerCondition": (".trigger", "DomoTriggerCondition"),
    "DomoTriggerEvent_Base": (".trigger", "DomoTriggerEvent_Base"),
    "DomoTriggerEvent_DatasetUpdated": (".trigger", "DomoTriggerEvent_DatasetUpdated"),
    "DomoTriggerEvent_Schedule": (".trigger", "DomoTriggerEvent_Schedule"),
    "DomoTriggerSettings": (".trigger", "DomoTriggerSettings"),
    "TriggerEventType": (".trigger", "TriggerEventType"),
}

__all__ = list(_EXPORTS.keys())


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module '{__name__}' has no attribute '{name}'")

    module_path, attr_name = _EXPORTS[name]
    module = import_module(module_path, __name__)
    value = getattr(module, attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(list(globals().keys()) + list(__all__))
