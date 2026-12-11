"""Integrations module with lazy imports to avoid circular dependencies."""

from __future__ import annotations

import importlib
from typing import Any

# Define what gets imported with "from domolibrary.integrations import *"
__all__ = [
    "Automation",
    "DeployAccount",
    "DescribeDataflowArtifactError",
    "DescribeDataflowArtifactNotFoundError",
    "DescribeDataflowArtifactPermissionError",
    "DescribeDataflowArtifactService",
    "DomoDataflowAnalyzer",
    "MermaidDiagram",
    "MermaidNode",
    "MermaidRelationship",
    "RoleHierarchy",
    "auth",
    "auth_utils",
    "get_auth_from_codeengine",
    "get_auth_with_providers",
    "shortcut_fn",
]


_EXPORTS: dict[str, tuple[str, str | None]] = {
    "Automation": ("domolibrary.integrations.Automation", None),
    "RoleHierarchy": ("domolibrary.integrations.RoleHierarchy", None),
    "shortcut_fn": ("domolibrary.integrations.shortcut_fn", None),
    "auth_utils": ("domolibrary.integrations.auth_utils", None),
    "auth": ("domolibrary.integrations.auth", None),
    "get_auth_from_codeengine": (
        "domolibrary.integrations.auth_utils",
        "get_auth_from_codeengine",
    ),
    "get_auth_with_providers": (
        "domolibrary.integrations.auth",
        "get_auth_with_providers",
    ),
    "DeployAccount": (
        "domolibrary.integrations.DeployAccount",
        "DeployAccount",
    ),
    "DomoDataflowAnalyzer": (
        "domolibrary.integrations.DomoDataflowAnalyzer",
        "DomoDataflowAnalyzer",
    ),
    "DescribeDataflowArtifactService": (
        "domolibrary.integrations.DescribeDataflowArtifacts",
        "DescribeDataflowArtifactService",
    ),
    "DescribeDataflowArtifactError": (
        "domolibrary.integrations.DescribeDataflowArtifacts",
        "DescribeDataflowArtifactError",
    ),
    "DescribeDataflowArtifactNotFoundError": (
        "domolibrary.integrations.DescribeDataflowArtifacts",
        "DescribeDataflowArtifactNotFoundError",
    ),
    "DescribeDataflowArtifactPermissionError": (
        "domolibrary.integrations.DescribeDataflowArtifacts",
        "DescribeDataflowArtifactPermissionError",
    ),
    "MermaidDiagram": (
        "domolibrary.integrations.graphs.mermaid",
        "MermaidDiagram",
    ),
    "MermaidNode": (
        "domolibrary.integrations.graphs.mermaid",
        "MermaidNode",
    ),
    "MermaidRelationship": (
        "domolibrary.integrations.graphs.mermaid",
        "MermaidRelationship",
    ),
}


def __getattr__(name: str) -> Any:
    if name not in _EXPORTS:
        raise AttributeError(
            f"module 'domolibrary.integrations' has no attribute {name}"
        )

    module_path, attr_name = _EXPORTS[name]
    module = importlib.import_module(module_path)

    if attr_name is None:
        return module

    return getattr(module, attr_name)


def __dir__() -> list[str]:
    return sorted(__all__)
