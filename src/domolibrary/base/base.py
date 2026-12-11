"""
Base classes and enums for the Domo entity system.

This module provides foundational classes and enhanced enums that serve as
the building blocks for all Domo entities and relationships.
"""

import abc
from collections.abc import Callable
from dataclasses import dataclass, fields
from enum import Enum
from typing import Any, ClassVar, TypeVar

from ..utils.convert import convert_snake_to_pascal

_EnumT = TypeVar("_EnumT", bound="DomoEnumMixin")


class DomoEnumMixin:
    """Enhanced Enum mixin with case-insensitive lookup and default value support.

    This mixin provides case-insensitive string matching and falls back to a default
    value when no match is found. All subclasses should define a 'default' member.
    """

    @classmethod
    def get(cls: type[_EnumT], value: Any) -> _EnumT | None:
        """Get enum member by case-insensitive string lookup.

        Args:
            value: String value to look up (case-insensitive)

        Returns:
            Enum member if found, otherwise the default member, or None if no default exists
        """
        if not isinstance(value, str):
            return getattr(cls, "default", None)

        # cls should be an Enum subclass at runtime
        for member in cls:  # type: ignore
            if member.name.lower() == value.lower():
                return member

        return getattr(cls, "default", None)

    @classmethod
    def _create_pseudo_member(cls, member_name: str, member_value: Any):
        """Create a pseudo enum member dynamically.

        This is used by _missing_() implementations to create enum members
        on-the-fly when they are accessed but not explicitly defined.

        Args:
            member_name: The name for the enum member (will be normalized)
            member_value: The value to assign to the enum member

        Returns:
            A pseudo enum member with _name_ and _value_ attributes set
        """
        # Normalize the member name (replace hyphens with underscores)
        normalized_name = member_name.replace("-", "_")

        # Create a raw enum instance
        pseudo_member = object.__new__(cls)
        pseudo_member._name_ = normalized_name
        pseudo_member._value_ = member_value

        return pseudo_member

    @classmethod
    def _missing_(cls: type[_EnumT], value: Any) -> _EnumT | None:
        """Handle missing enum values with case-insensitive fallback.

        Args:
            value: The value that wasn't found

        Returns:
            Enum member if case-insensitive match found, otherwise default, or None if no default exists
        """
        if isinstance(value, str):
            value_lower = value.lower()
            # cls should be an Enum subclass at runtime
            for member in cls:  # type: ignore
                if (
                    hasattr(member, "name")
                    and isinstance(member.name, str)
                    and member.name.lower() == value_lower
                ):
                    return member

        return getattr(cls, "default", None)


class DomoEnum(DomoEnumMixin, Enum):
    default = "UNKNOWN"


@dataclass
class DomoBase(abc.ABC):  # noqa: B024
    """Abstract base class for all Domo objects.

    This class serves as the foundation for all Domo entities and managers,
    providing a common interface and ensuring consistent implementation
    across the inheritance hierarchy.

    Property Serialization Extension:
        Subclasses may declare a tuple ``__serialize_properties__`` containing
        property (or attribute) names that should be appended to the default
        dataclass field serialization performed by [`to_dict`][].

        Example::

            from typing import ClassVar

            @dataclass
            class MyEntity(DomoBase):
                id: str
                value: int
                __serialize_properties__: ClassVar[tuple] = ("display_url",)

                @property
                def display_url(self) -> str:  # will be included automatically
                    return f"https://example.com/{self.id}"

            MyEntity(id="123", value=5).to_dict()
            # {'id': '123', 'value': 5, 'displayUrl': 'https://example.com/123'}

            MyEntity(id="123", value=5).to_dict(return_snake_case=True)
            # {'id': '123', 'value': 5, 'display_url': 'https://example.com/123'}

        Notes:
            * Only fields with ``repr=True`` and non-None values are emitted.
            * Properties listed in ``__serialize_properties__`` are always included (even if None).
            * Properties that raise exceptions are skipped safely.
            * Dataclass fields take precedence over property names with the same identifier.
            * Use ``return_snake_case=True`` to get snake_case keys instead of camelCase.
    """

    __serialize_properties__: ClassVar[tuple[str, ...]] = ()

    def to_dict(  # noqa: C901
        self, override_fn: Callable | None = None, return_snake_case: bool = False
    ) -> dict:
        """Convert dataclass to dictionary with camelCase or snake_case keys, excluding fields with repr=False.

        Args:
            override_fn: Optional callable that receives ``self`` and returns the final dictionary.
                        Bypasses default behavior entirely.
            return_snake_case: If True, return keys in snake_case. If False (default), return camelCase.

        Returns:
            dict: Dictionary with camelCase (default) or snake_case keys and corresponding values.
        """
        if override_fn:
            return override_fn(self)

        def _serialize_value(value: Any) -> Any:
            """Recursively serialize values, handling objects with to_dict methods."""
            if value is None:
                return None
            if hasattr(value, "to_dict") and callable(value.to_dict):
                return value.to_dict(return_snake_case=return_snake_case)
            if isinstance(value, list):
                return [_serialize_value(item) for item in value]
            if isinstance(value, dict):
                return {k: _serialize_value(v) for k, v in value.items()}
            return value

        # Start with dataclass fields (only include fields with repr=True)
        result: dict[str, Any] = {}

        # Build set of property names to force-include from __serialize_properties__
        force_include_fields = set()
        if getattr(self, "__serialize_properties__", None):
            force_include_fields = set(self.__serialize_properties__)  # type: ignore[attr-defined]

        for fld in fields(self):
            # Include field if: (repr=True and not None) OR (in __serialize_properties__)
            should_include = (fld.repr and getattr(self, fld.name) is not None) or (
                fld.name in force_include_fields
            )

            if should_include:
                key = (
                    fld.name if return_snake_case else convert_snake_to_pascal(fld.name)
                )
                result[key] = _serialize_value(getattr(self, fld.name))

        # Append whitelisted properties / attributes (non-dataclass fields only)
        if getattr(self, "__serialize_properties__", None):
            for prop_name in self.__serialize_properties__:  # type: ignore[attr-defined]
                # Skip if it's already a dataclass field (already handled above)
                if any(f.name == prop_name for f in fields(self)):
                    continue
                try:
                    value = getattr(self, prop_name)
                    # Include properties even if None to ensure consistent DataFrame columns
                    key = (
                        prop_name
                        if return_snake_case
                        else convert_snake_to_pascal(prop_name)
                    )
                    result[key] = _serialize_value(value)
                except (
                    AttributeError,
                    TypeError,
                    ValueError,
                ):  # pragma: no cover - defensive; skip failing properties
                    continue

        return result


__all__ = [
    "DomoBase",
    "DomoEnum",
    "DomoEnumMixin",
]
