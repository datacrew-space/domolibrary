from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

__all__ = ["DomoWorkflow_Edge"]


@dataclass
class DomoWorkflow_Edge:
    """Represents a workflow edge (defaultEdge or conditionEdge)."""

    id: str
    source: str
    target: str
    edge_type: str = "defaultEdge"  # "defaultEdge" | "conditionEdge"
    path: list | None = field(default=None, repr=False)
    title: str | None = None  # conditionEdge title / label
    condition_type: str | None = None  # "Default" | "Expression"
    position: dict[str, float] | None = None
    source_position: str | None = None
    target_position: str | None = None
    data: dict = field(default_factory=dict, repr=False)  # full raw data dict
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> DomoWorkflow_Edge:
        data = obj.get("data") or {}
        return cls(
            id=obj.get("id", ""),
            source=obj.get("source", ""),
            target=obj.get("target", ""),
            edge_type=obj.get("type", "defaultEdge"),
            path=data.get("path"),
            title=data.get("title"),
            condition_type=data.get("type"),  # "Default" | "Expression"
            position=data.get("position"),
            source_position=data.get("sourcePosition"),
            target_position=data.get("targetPosition"),
            data=data,
            raw=obj,
        )

    def to_dict(self) -> dict[str, Any]:
        # Start from raw data so unknown fields are preserved
        out_data: dict[str, Any] = dict(self.data)
        # Overwrite with our typed fields; path is required non-null
        out_data["path"] = self.path if self.path is not None else []
        if self.source_position is not None:
            out_data["sourcePosition"] = self.source_position
        if self.target_position is not None:
            out_data["targetPosition"] = self.target_position
        if self.position is not None:
            out_data["position"] = self.position
        if self.title is not None:
            out_data["title"] = self.title
        if self.condition_type is not None:
            out_data["type"] = self.condition_type
        out: dict[str, Any] = {
            "id": self.id,
            "source": self.source,
            "target": self.target,
            "type": self.edge_type,
            "data": out_data,
        }
        # Preserve cosmetic top-level fields
        for key in ("style", "index", "arrowHeadType"):
            if key in self.raw:
                out[key] = self.raw[key]
        return out

    @classmethod
    def create(
        cls,
        source_id: str,
        target_id: str,
        title: str | None = None,
        edge_type: str = "defaultEdge",
        condition_type: str | None = None,
        edge_id: str | None = None,
    ) -> DomoWorkflow_Edge:
        """Build an edge programmatically."""
        return cls(
            id=edge_id or str(uuid.uuid4()),
            source=source_id,
            target=target_id,
            edge_type="conditionEdge" if title else edge_type,
            title=title,
            condition_type=condition_type,
            position={"x": 0.0, "y": 0.0} if title else None,
            raw={},
        )
