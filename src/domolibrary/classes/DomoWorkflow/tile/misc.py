from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..parameter import DomoWorkflow_Parameter
from .base import DomoWorkflow_Tile, register_tile_type

__all__ = [
    "DomoWorkflow_Tile_AiAgent",
    "DomoWorkflow_Tile_DatasetQuery",
    "DomoWorkflow_Tile_Empty",
    "DomoWorkflow_Tile_Parallel",
    "DomoWorkflow_Tile_UserTask",
]


@register_tile_type("parallelGatewayNode")
@dataclass
class DomoWorkflow_Tile_Parallel(DomoWorkflow_Tile):
    """Fan-out / fan-in gateway tile (parallelGatewayNode)."""


@register_tile_type("EMPTY")
@dataclass
class DomoWorkflow_Tile_Empty(DomoWorkflow_Tile):
    """Placeholder / work-in-progress tile (EMPTY)."""


@register_tile_type("userTaskNode")
@dataclass
class DomoWorkflow_Tile_UserTask(DomoWorkflow_Tile):
    """Human-in-the-loop approval tile (userTaskNode)."""

    config_type: str | None = None
    email: dict = field(default_factory=dict, repr=False)

    def _extract_fields(self, data: dict) -> None:
        self.config_type = data.get("configType")
        self.email = data.get("email") or {}

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        if self.config_type is not None:
            base["data"]["configType"] = self.config_type
        if self.email:
            base["data"]["email"] = self.email
        return base


@register_tile_type("AI_AGENT")
@dataclass
class DomoWorkflow_Tile_AiAgent(DomoWorkflow_Tile):
    """AI agent action tile (AI_AGENT).

    `agent` is preserved as a raw dict because it contains AI-agent-specific
    fields (`context`, `instructions`, `tools`, `outputDescriptions`) that
    extend the standard parameter shape.
    """

    prompt: DomoWorkflow_Parameter | None = None
    result: DomoWorkflow_Parameter | None = None
    agent: dict = field(default_factory=dict, repr=False)  # raw — has extra fields

    def _extract_fields(self, data: dict) -> None:
        if data.get("prompt"):
            self.prompt = DomoWorkflow_Parameter.from_dict(data["prompt"])
        if data.get("result"):
            self.result = DomoWorkflow_Parameter.from_dict(data["result"])
        self.agent = data.get("agent") or {}

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        d = base["data"]
        if self.prompt is not None:
            d["prompt"] = self.prompt.to_dict()
        if self.result is not None:
            d["result"] = self.result.to_dict()
        if self.agent:
            d["agent"] = self.agent
        return base


@register_tile_type("DATASET_QUERY_TASK")
@dataclass
class DomoWorkflow_Tile_DatasetQuery(DomoWorkflow_Tile):
    """Dataset query tile (DATASET_QUERY_TASK)."""

    dataset: DomoWorkflow_Parameter | None = None
    query: DomoWorkflow_Parameter | None = None
    result: DomoWorkflow_Parameter | None = None

    def _extract_fields(self, data: dict) -> None:
        if data.get("dataset"):
            self.dataset = DomoWorkflow_Parameter.from_dict(data["dataset"])
        if data.get("query"):
            self.query = DomoWorkflow_Parameter.from_dict(data["query"])
        if data.get("result"):
            self.result = DomoWorkflow_Parameter.from_dict(data["result"])

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        d = base["data"]
        if self.dataset is not None:
            d["dataset"] = self.dataset.to_dict()
        if self.query is not None:
            d["query"] = self.query.to_dict()
        if self.result is not None:
            d["result"] = self.result.to_dict()
        return base
