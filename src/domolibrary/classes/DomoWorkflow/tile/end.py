from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .base import DomoWorkflow_Tile, register_tile_type

__all__ = ["DomoWorkflow_Tile_End"]


@register_tile_type("endNode")
@dataclass
class DomoWorkflow_Tile_End(DomoWorkflow_Tile):
    """The end (endNode) tile."""

    terminating: bool = False

    def _extract_fields(self, data: dict) -> None:
        self.terminating = data.get("terminating", False)

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base["data"]["terminating"] = self.terminating
        return base
