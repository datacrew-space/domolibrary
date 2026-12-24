"""Lineage handler for Dataflow entities."""

from __future__ import annotations

__all__ = ["DomoLineage_Dataflow"]

from dataclasses import dataclass

from ..subentity.lineage.base import DomoLineage, register_lineage


@register_lineage("DomoDataflow", "MagicETL_Dataflow")
@dataclass
class DomoLineage_Dataflow(DomoLineage):
    """Lineage handler for dataflow entities."""
