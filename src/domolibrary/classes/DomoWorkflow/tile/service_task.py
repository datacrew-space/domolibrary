from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

from ..parameter import DomoWorkflow_Parameter
from .base import DomoWorkflow_Tile, register_tile_type

__all__ = ["DomoWorkflow_Tile_ServiceTask"]


@register_tile_type("serviceTaskNode")
@dataclass
class DomoWorkflow_Tile_ServiceTask(DomoWorkflow_Tile):
    """Generic action tile (serviceTaskNode).

    When task_type == 'nebulaFunction' the registry will dispatch to
    DomoWorkflow_Tile_CodeEngine instead; this class handles all other
    task types (None, 'artificialIntelligence', …).
    """

    # taskType -> subclass built by `from_dict`. Subclasses register themselves with
    # `class X(DomoWorkflow_Tile_ServiceTask, task_type="nebulaFunction")`.
    _task_type_classes: ClassVar[dict[str, type[DomoWorkflow_Tile_ServiceTask]]] = {}

    def __init_subclass__(cls, task_type: str | None = None, **kwargs):
        """Register subclasses that handle one `taskType` of service task."""
        super().__init_subclass__(**kwargs)
        if task_type:
            DomoWorkflow_Tile_ServiceTask._task_type_classes[task_type] = cls

    task_type: str | None = None
    metadata: dict = field(default_factory=dict, repr=False)
    inputs: list[DomoWorkflow_Parameter] = field(default_factory=list, repr=False)
    outputs: list[DomoWorkflow_Parameter] = field(default_factory=list, repr=False)
    uses_structured_outputs: bool = False
    selected_task_title: str | None = None
    selected_task_description: str | None = None

    # serviceTaskNode has secondary dispatch by task_type — handled in from_dict below.
    @classmethod
    def from_dict(
        cls, obj: dict[str, Any], index: int = 0
    ) -> DomoWorkflow_Tile_ServiceTask:
        data = obj.get("data") or {}
        task_type = data.get("taskType")

        # Secondary dispatch by taskType (e.g. nebulaFunction -> CodeEngine tile)
        target_cls = DomoWorkflow_Tile_ServiceTask._task_type_classes.get(
            task_type, cls
        )

        position = obj.get("position") or data.get("position") or {}
        instance = target_cls(
            id=obj.get("id", ""),
            tile_type=obj.get("type", "serviceTaskNode"),
            index=index,
            x=position.get("x", 0.0),
            y=position.get("y", 0.0),
            title=data.get("title"),
            dimensions=data.get("dimensions"),
            data=data,
            raw=obj,
        )
        instance._extract_fields(data)
        return instance

    def _extract_fields(self, data: dict) -> None:
        self.task_type = data.get("taskType")
        self.metadata = data.get("metadata") or {}
        self.inputs = [
            DomoWorkflow_Parameter.from_dict(p) for p in (data.get("input") or [])
        ]
        self.outputs = [
            DomoWorkflow_Parameter.from_dict(p) for p in (data.get("output") or [])
        ]
        self.uses_structured_outputs = data.get("usesStructuredOutputs", False)
        self.selected_task_title = data.get("selectedTaskTitle")
        self.selected_task_description = data.get("selectedTaskDescription")

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        d = base["data"]
        d["taskType"] = self.task_type
        d["metadata"] = self.metadata
        d["input"] = [{**p.to_dict(), "flag": p.flag or "input"} for p in self.inputs]
        d["output"] = [
            {**p.to_dict(), "flag": p.flag or "output"} for p in self.outputs
        ]
        d["usesStructuredOutputs"] = self.uses_structured_outputs
        if self.selected_task_title is not None:
            d["selectedTaskTitle"] = self.selected_task_title
        if self.selected_task_description is not None:
            d["selectedTaskDescription"] = self.selected_task_description
        return base
