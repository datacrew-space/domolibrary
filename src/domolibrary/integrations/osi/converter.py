"""Abstract base converter for OSI semantic layer output."""

from __future__ import annotations

__all__ = ["SemanticConverter"]

from abc import ABC, abstractmethod
from typing import Any


class SemanticConverter(ABC):
    """Abstract base converter for OSI semantic layer.

    Converters transform Domo source definitions (DataModelTemplate,
    ViewDefinition) into OSI-compliant semantic model output.

    All conversion is synchronous — operates on pre-loaded data objects.
    """

    @abstractmethod
    def convert(self, source: Any, datasets: dict, **options) -> list:
        """Convert source definition to a list of OsiSemanticModels.

        Args:
            source: A DataModelTemplate or ViewDefinition
            datasets: dict mapping datasource_id -> DomoDataset (or None)
            **options: Converter-specific options

        Returns:
            list[OsiSemanticModel]
        """

    @abstractmethod
    def export_to_file(self, output: list, file_path: str, **options) -> None:
        """Export converted semantic models to file.

        Args:
            output: Result from convert()
            file_path: Destination file path
            **options: format="yaml" (default) | "json"
        """
