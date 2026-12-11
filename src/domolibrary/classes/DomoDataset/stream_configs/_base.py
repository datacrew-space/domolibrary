"""Base classes and utilities for stream configurations.

This module contains:
- StreamConfig_Base: Base class for typed stream configs (AccountConfig-style)
- register_stream_config: Decorator for registering typed config classes
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ....base.base import DomoBase
from ....routes.dataset.stream import Stream_CRUD_Error, Stream_GET_Error

__all__ = [
    "StreamConfig_Base",
    "Stream_CRUD_Error",
    "Stream_GET_Error",
    "register_stream_config",
]


# ============================================================================
# Config Registry (follows AccountConfig pattern)
# ============================================================================

_CONFIG_REGISTRY: dict[str, type[StreamConfig_Base]] = {}


def register_stream_config(data_provider_type: str):
    """Decorator to register a StreamConfig_Base subclass.

    Args:
        data_provider_type: The data provider type identifier (e.g., 'snowflake')

    Example:
        @register_stream_config('snowflake')
        @dataclass
        class Snowflake_StreamConfig(StreamConfig_Base):
            data_provider_type: str = "snowflake"
            query: str = None
            database_name: str = None
    """

    def decorator(cls: type[StreamConfig_Base]) -> type[StreamConfig_Base]:
        _CONFIG_REGISTRY[data_provider_type] = cls
        return cls

    return decorator


# ============================================================================
# Utility Functions
# ============================================================================


def _camel_to_snake(name: str) -> str:
    """Convert camelCase to snake_case."""
    name = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub("([a-z0-9])([A-Z])", r"\1_\2", name).lower()


def _snake_to_camel(name: str) -> str:
    """Convert snake_case to camelCase."""
    components = name.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


# ============================================================================
# StreamConfig_Base (follows AccountConfig pattern)
# ============================================================================


@dataclass
class StreamConfig_Base(DomoBase):
    """Base class for typed stream configurations.

    Similar to DomoAccount_Config, this provides a consistent interface
    for handling stream execution parameters across different data providers.
    """

    data_provider_type: str = None
    parent: Any = field(repr=False, default=None)
    raw: dict = field(default_factory=dict, repr=False)

    _field_map: dict = field(default_factory=dict, repr=False, init=False)
    _fields_for_export: list[str] = field(default_factory=list, repr=False, init=False)

    @classmethod
    def from_dict(cls, obj: dict[str, Any], parent: Any = None):
        """Create StreamConfig from dictionary of config parameters."""
        field_map = {}
        if "_field_map" in cls.__dataclass_fields__:
            field_map_field = cls.__dataclass_fields__["_field_map"]
            if (
                hasattr(field_map_field, "default_factory")
                and field_map_field.default_factory
            ):
                field_map = field_map_field.default_factory()

        init_kwargs = {}
        for api_key, api_value in obj.items():
            python_attr = field_map.get(api_key)
            if not python_attr:
                python_attr = _camel_to_snake(api_key)

            if python_attr in cls.__dataclass_fields__:
                init_kwargs[python_attr] = api_value

        return cls(parent=parent, raw=obj, **init_kwargs)

    def to_dict(
        self,
        return_snake_case: bool = False,
        *,
        for_api: bool = True,
    ) -> list[dict] | dict:
        """Convert to list of config dictionaries for API submission or export."""
        reverse_map = {v: k for k, v in self._field_map.items()}

        export_fields = self._fields_for_export or [
            f
            for f in self.__dataclass_fields__
            if not f.startswith("_")
            and f not in ["data_provider_type", "parent", "raw"]
        ]

        if for_api:
            result = []
            for attr_name in export_fields:
                value = getattr(self, attr_name, None)
                if value is not None:
                    api_key = reverse_map.get(attr_name, _snake_to_camel(attr_name))
                    result.append(
                        {"name": api_key, "type": "string", "value": str(value)}
                    )
            return result

        result: dict[str, Any] = {}
        for attr_name in export_fields:
            value = getattr(self, attr_name, None)
            if value is None:
                continue
            key = (
                attr_name
                if return_snake_case
                else reverse_map.get(attr_name, _snake_to_camel(attr_name))
            )
            result[key] = value

        return result


# ============================================================================
# Import platform-specific configs to trigger registration
# ============================================================================
