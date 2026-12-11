"""
DomoDataset Package

This package provides comprehensive dataset management functionality for Domo instances,
including dataset operations, schema management, PDP policies, streaming capabilities,
and connector management.
"""

from __future__ import annotations

from importlib import import_module

_EXPORTS: dict[str, tuple[str, str]] = {
    # Main dataset classes
    "DomoDataset": (".core", "DomoDataset"),
    "DomoDataset_Default": (".core", "DomoDataset_Default"),
    "DomoDatasetView": (".core", "DomoDatasetView"),
    "DomoSemanticModel": (".semantic_model", "DomoSemanticModel"),
    "DomoSemanticModels": (".semantic_model", "DomoSemanticModels"),
    "DomoDatasets": (".manager", "DomoDatasets"),
    "DomoDatasetAccessController": (
        ".access_controller",
        "DomoDatasetAccessController",
    ),
    # AI Readiness
    "DomoDataset_AI_Readiness": (".ai_readiness", "DomoDataset_AI_Readiness"),
    "AI_Readiness_Column": (".ai_readiness", "AI_Readiness_Column"),
    # AI Readiness Lineage
    "LineageEntityInfo": (".ai_readiness_lineage", "LineageEntityInfo"),
    "AIReadinessLineageReport": (".ai_readiness_lineage", "AIReadinessLineageReport"),
    "generate_lineage_report": (".ai_readiness_lineage", "generate_lineage_report"),
    "auto_fill_lineage_context": (".ai_readiness_lineage", "auto_fill_lineage_context"),
    "batch_populate_lineage": (".ai_readiness_lineage", "batch_populate_lineage"),
    # Schema management
    "DomoDataset_Schema": (".schema", "DomoDataset_Schema"),
    "DomoDataset_Schema_Column": (".schema", "DomoDataset_Schema_Column"),
    "DatasetSchema_Types": (".schema", "DatasetSchema_Types"),
    "DatasetSchema_InvalidSchemaError": (".schema", "DatasetSchema_InvalidSchemaError"),
    # PDP functionality
    "PDPPolicy": (".pdp", "PDPPolicy"),
    "PdpParameter": (".pdp", "PdpParameter"),
    "DatasetPdpPolicies": (".pdp", "DatasetPdpPolicies"),
    # Streaming
    "DomoStream": (".stream", "DomoStream"),
    "DomoStreams": (".stream", "DomoStreams"),
    # Conformed properties
    "ConformedProperty": (".stream_configs", "ConformedProperty"),
    "CONFORMED_PROPERTIES": (".stream_configs", "CONFORMED_PROPERTIES"),
    # Connectors
    "DomoConnector": (".connector", "DomoConnector"),
    "DomoConnectors": (".connector", "DomoConnectors"),
    # Lineage
    "DomoLineage_Dataset": (".lineage", "DomoLineage_Dataset"),
    "DomoLineageLink_Dataset": (".lineage", "DomoLineageLink_Dataset"),
    # View definition
    "DomoDatasetView_DefinitionManager": (
        ".manager_view_definition",
        "DomoDatasetView_DefinitionManager",
    ),
    "ViewDefinition": (".view_definition", "ViewDefinition"),
    # Formulas manager
    "DomoDataset_FormulasManager": (".manager_formulas", "DomoDataset_FormulasManager"),
    "ViewColumn": (".view_definition", "ViewColumn"),
    "ViewFromItem": (".view_definition", "ViewFromItem"),
    "ViewJoin": (".view_definition", "ViewJoin"),
    "ViewColumnMapping": (".view_definition", "ViewColumnMapping"),
    # Data-model (semantic model) definition
    "DomoSemanticModel_ModelManager": (
        ".manager_data_model",
        "DomoSemanticModel_ModelManager",
    ),
    "DataModelTemplate": (".data_model_definition", "DataModelTemplate"),
    "DataModelObject": (".data_model_definition", "DataModelObject"),
    "DataModelRelationship": (".data_model_definition", "DataModelRelationship"),
    "DataModelColumn": (".data_model_definition", "DataModelColumn"),
    # Join validation
    "JoinValidationResult": (".join_validator", "JoinValidationResult"),
    "validate_relationships": (".join_validator", "validate_relationships"),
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
