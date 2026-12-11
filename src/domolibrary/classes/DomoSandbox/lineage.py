"""Lineage handler for sandbox/repository entities."""

from __future__ import annotations

__all__ = ["DomoLineage_Sandbox"]

from dataclasses import dataclass

from ..subentity.lineage.base import DomoLineage, register_lineage


@register_lineage("DomoRepository")
@dataclass
class DomoLineage_Sandbox(DomoLineage):
    """Lineage handler for sandbox/repository entities."""
