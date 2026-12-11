"""Entity-class entrypoints.

This package is the preferred scripting surface for agents and automation.
Import entity modules (for example ``domolibrary.classes.DomoDataset``) rather
than scripting directly against ``domolibrary.routes``.

The exports below intentionally expose high-traffic entity modules used by
scripts while keeping imports lazy to avoid circular-import regressions.
"""

from __future__ import annotations

from importlib import import_module
from types import ModuleType

_MODULE_EXPORTS: dict[str, str] = {
    # Most-used entity modules in scripts.
    "DomoAccount": ".DomoAccount",
    "DomoAppStudio": ".DomoAppStudio",
    "DomoApplication": ".DomoApplication",
    "DomoCard": ".DomoCard",
    "DomoCodeEngine": ".DomoCodeEngine",
    "DomoDataflow": ".DomoDataflow",
    "DomoDataset": ".DomoDataset",
    "DomoEverywhere": ".DomoEverywhere",
    "DomoGroup": ".DomoGroup",
    "DomoInstanceConfig": ".DomoInstanceConfig",
    "DomoJupyter": ".DomoJupyter",
    "DomoPage": ".DomoPage",
    "DomoUser": ".DomoUser",
    "DomoWorkflow": ".DomoWorkflow",
}

__all__ = sorted(_MODULE_EXPORTS.keys())


def __getattr__(name: str) -> ModuleType:
    module_path = _MODULE_EXPORTS.get(name)
    if module_path is None:
        raise AttributeError(f"module '{__name__}' has no attribute '{name}'")

    module = import_module(module_path, __name__)
    globals()[name] = module
    return module


def __dir__() -> list[str]:
    return sorted(list(globals().keys()) + __all__)
