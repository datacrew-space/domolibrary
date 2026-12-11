"""
DomoBeastMode Package

This package provides typed access to Domo beast mode (calculated field) templates,
including the template definition, entity class, and search/list manager.
"""

from __future__ import annotations

from importlib import import_module

_EXPORTS: dict[str, tuple[str, str]] = {
    # Core entity
    "DomoBeastMode": (".core", "DomoBeastMode"),
    "DomoBeastMode_TemplateManager": (".core", "DomoBeastMode_TemplateManager"),
    # Template definition
    "BeastModeTemplate": (".template_definition", "BeastModeTemplate"),
    # Manager
    "DomoBeastModes": (".manager", "DomoBeastModes"),
}

__all__ = list(_EXPORTS.keys())


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module '{__name__}' has no attribute '{name}'")

    module_path, attr_name = _EXPORTS[name]
    module = import_module(module_path, __name__)
    value = getattr(module, attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(list(globals().keys()) + list(__all__))
