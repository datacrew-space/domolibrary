from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = ["VALID_DATA_TYPES", "DomoWorkflow_Parameter"]

VALID_DATA_TYPES = {
    "text",
    "boolean",
    "number",
    "date",
    "dateTime",
    "decimal",
    "duration",
    "object",
    "person",
    "dataset",
    "group",
    "time",
}


@dataclass
class DomoWorkflow_Parameter:
    """Represents a single input or output parameter on a workflow or tile."""

    id: str | None
    param_name: str
    display_name: str
    data_type: str
    is_list: bool = False
    required: bool = True
    nullable: bool = False
    value: Any = None
    flag: str | None = None  # "input" | "output"
    visible: bool = True
    children: list = field(default_factory=list, repr=False)
    ai_description: str | None = None
    config_type: str | None = None
    custom_mapping_type: str | None = None
    entity_sub_type: str | None = None
    mapped_to: str | None = None
    default_values: Any = None
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> DomoWorkflow_Parameter:
        return cls(
            id=obj.get("id"),
            param_name=obj.get("paramName", ""),
            display_name=obj.get("displayName", ""),
            data_type=obj.get("dataType", "text"),
            is_list=obj.get("isList", False),
            required=obj.get("required", True),
            nullable=obj.get("nullable", False),
            value=obj.get("value"),
            flag=obj.get("flag"),
            visible=obj.get("visible", True),
            children=obj.get("children") or [],
            ai_description=obj.get("aiDescription"),
            config_type=obj.get("configType"),
            custom_mapping_type=obj.get("customMappingType"),
            entity_sub_type=obj.get("entitySubType"),
            mapped_to=obj.get("mappedTo"),
            default_values=obj.get("defaultValues"),
            raw=obj,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize, emitting `nullable` / `defaultValues` only when meaningful.

        Domo omits these keys on some parameters (AI agent, dataset query). They
        are written back only if the source payload carried them or the value
        was set to something other than the default, so a read-then-write
        round trip adds nothing.
        """
        out = {
            "id": self.id,
            "paramName": self.param_name,
            "displayName": self.display_name,
            "dataType": self.data_type,
            "isList": self.is_list,
            "required": self.required,
            "value": self.value,
            "flag": self.flag,
            "visible": self.visible,
            "children": self.children,
            "aiDescription": self.ai_description,
            "configType": self.config_type,
            "customMappingType": self.custom_mapping_type,
            "entitySubType": self.entity_sub_type,
            "mappedTo": self.mapped_to,
        }
        if "nullable" in self.raw or self.nullable:
            out["nullable"] = self.nullable
        if "defaultValues" in self.raw or self.default_values is not None:
            out["defaultValues"] = self.default_values
        return out

    @classmethod
    def create(
        cls,
        param_name: str,
        display_name: str | None = None,
        data_type: str = "text",
        required: bool = True,
        is_list: bool = False,
        value: Any = None,
        flag: str | None = None,
    ) -> DomoWorkflow_Parameter:
        """Ergonomic factory for building parameters programmatically."""
        return cls(
            id=None,
            param_name=param_name,
            display_name=display_name or param_name,
            data_type=data_type,
            is_list=is_list,
            required=required,
            value=value,
            flag=flag,
            # Programmatic parameters always carry these keys on the wire.
            raw={"nullable": False, "defaultValues": None},
        )
