from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from ..parameter import DomoWorkflow_Parameter
from .service_task import DomoWorkflow_Tile_ServiceTask

__all__ = ["DomoWorkflow_Tile_CodeEngine"]


@dataclass
class DomoWorkflow_Tile_CodeEngine(
    DomoWorkflow_Tile_ServiceTask, task_type="nebulaFunction"
):
    """serviceTaskNode with taskType='nebulaFunction' — a CodeEngine action tile.

    This is the primary tile type for programmatic workflow construction.
    Use the `create()` classmethod for the cleanest ergonomics.
    """

    package_id: str | None = None
    function_name: str | None = None
    package_version: str | None = None
    settings: dict = field(default_factory=dict, repr=False)

    def _extract_fields(self, data: dict) -> None:
        super()._extract_fields(data)
        meta = self.metadata or {}
        self.package_id = meta.get("packageId")
        self.function_name = meta.get("functionName")
        self.package_version = meta.get("version")
        self.settings = meta.get("settings") or {}

    def to_dict(self) -> dict[str, Any]:
        # Merge typed fields into existing metadata so extra keys (e.g. packageName) survive
        self.metadata = {
            **self.metadata,
            "packageId": self.package_id,
            "functionName": self.function_name,
            "version": self.package_version,
            "settings": self.settings,
        }
        return super().to_dict()

    @classmethod
    def create(
        cls,
        title: str,
        package_id: str,
        function_name: str,
        version: str,
        inputs: list[DomoWorkflow_Parameter] | None = None,
        outputs: list[DomoWorkflow_Parameter] | None = None,
        settings: dict | None = None,
        tile_id: str | None = None,
        x: float = 0.0,
        y: float = 0.0,
    ) -> DomoWorkflow_Tile_CodeEngine:
        """Build a CodeEngine tile programmatically — no raw dict needed.

        Args:
            title: Display name shown on the tile in the Domo UI.
            package_id: CodeEngine package identifier.
            function_name: Name of the function to invoke.
            version: Package version string (e.g. "1.0.0").
            inputs: Parameter list for the tile's inputs.
            outputs: Parameter list for the tile's outputs.
            settings: Extra metadata settings dict (optional).
            tile_id: Override the auto-generated UUID for the tile id.
            x: Canvas x position.
            y: Canvas y position.
        """
        metadata = {
            "packageId": package_id,
            "functionName": function_name,
            "version": version,
            "settings": settings or {},
        }
        data = {
            "title": title,
            "taskType": "nebulaFunction",
            "metadata": metadata,
            "input": [p.to_dict() for p in (inputs or [])],
            "output": [p.to_dict() for p in (outputs or [])],
            "usesStructuredOutputs": False,
            "position": {"x": x, "y": y},
        }
        return cls(
            id=tile_id or str(uuid.uuid4()),
            tile_type="serviceTaskNode",
            index=0,
            x=x,
            y=y,
            title=title,
            data=data,
            raw={},
            task_type="nebulaFunction",
            metadata=metadata,
            inputs=inputs or [],
            outputs=outputs or [],
            package_id=package_id,
            function_name=function_name,
            package_version=version,
            settings=settings or {},
        )
