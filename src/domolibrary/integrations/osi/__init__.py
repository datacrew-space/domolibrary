"""OSI Semantic Layer integration for domolibrary.

Exports Domo Data Models and Dataset Views (DSVs) into the Open Semantic
Index (OSI) format — a vendor-neutral semantic layer schema that can be
consumed by AI agents and BI tooling.

Phase 1.0 scope:
    - DataModelTemplate → list[OsiSemanticModel]  via DataModelConverter
    - ViewDefinition → list[OsiSemanticModel]     via DsvConverter
    - YAML / JSON file export via export_to_file()
    - Live DomoSemanticModel → list[OsiSemanticModel] via from_domo_semantic_model()

Phase 1.5 scope (shipped):
    - Beast Mode aggregated columns → OsiMetric via Beast Mode route
      (``DataModelConverter.convert(..., beastmodes=..., domo_instance=...)``,
      wired end-to-end through ``from_domo_semantic_model()``)
    - AI_Readiness_Column subType == "METRIC" → OsiMetric (primary path,
      DataModelConverter and DsvConverter both)
    - DOMO_BEAST_MODE() reference resolution — exported metric expressions
      are self-contained; an unresolved reference raises
      ``UnresolvedBeastModeReferenceError`` rather than shipping silently

Usage:
    from domolibrary.integrations.osi import from_domo_semantic_model

    osi_models = await from_domo_semantic_model(domo_semantic_model)
    for m in osi_models:
        print(m.to_yaml)
"""

from __future__ import annotations

from .base_converter import UnresolvedBeastModeReferenceError
from .converter import SemanticConverter
from .data_model_converter import DataModelConverter
from .dsv_converter import DsvConverter
from .from_domo import from_domo_semantic_model
from .mermaid_converter import OsiMermaidConverter
from .models import (
    OsiDimension,
    OsiEntity,
    OsiMetric,
    OsiRelationship,
    OsiSemanticModel,
)

__all__ = [
    "DataModelConverter",
    "DsvConverter",
    "OsiDimension",
    "OsiEntity",
    "OsiMermaidConverter",
    "OsiMetric",
    "OsiRelationship",
    "OsiSemanticModel",
    "SemanticConverter",
    "UnresolvedBeastModeReferenceError",
    "from_domo_semantic_model",
]
