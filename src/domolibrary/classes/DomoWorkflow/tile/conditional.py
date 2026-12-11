from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .base import DomoWorkflow_Tile, register_tile_type

__all__ = ["DomoWorkflow_Tile_Conditional"]


@register_tile_type("conditionalGatewayNode")
@dataclass
class DomoWorkflow_Tile_Conditional(DomoWorkflow_Tile):
    """Branch gateway tile (conditionalGatewayNode)."""

    inclusive: bool = False

    def _extract_fields(self, data: dict) -> None:
        self.inclusive = data.get("inclusive", False)

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base["data"]["inclusive"] = self.inclusive
        return base
