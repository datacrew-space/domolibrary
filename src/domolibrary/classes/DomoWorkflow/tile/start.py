from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..parameter import DomoWorkflow_Parameter
from .base import DomoWorkflow_Tile, register_tile_type

__all__ = ["DomoWorkflow_Tile_Start"]


@register_tile_type("rootNode")
@dataclass
class DomoWorkflow_Tile_Start(DomoWorkflow_Tile):
    """The start (rootNode) tile — one per workflow."""

    is_form_start: bool = False
    form_id: str | None = None
    inputs: list[DomoWorkflow_Parameter] = field(default_factory=list, repr=False)

    def _extract_fields(self, data: dict) -> None:
        self.is_form_start = data.get("isFormStart", False)
        self.form_id = data.get("formId")
        self.inputs = [
            DomoWorkflow_Parameter.from_dict(p) for p in (data.get("input") or [])
        ]

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base["data"]["isFormStart"] = self.is_form_start
        base["data"]["formId"] = self.form_id
        base["data"]["input"] = [
            {**p.to_dict(), "flag": p.flag or "input"} for p in self.inputs
        ]
        return base
