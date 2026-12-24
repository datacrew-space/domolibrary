"""Protocol types for DomoDataset helpers.

Lets managers type their parent without importing ``view`` (which imports the
managers).
"""

from __future__ import annotations

__all__ = ["DomoDatasetViewParent"]

from typing import Protocol

from ...auth.base import DomoAuth


class DomoDatasetViewParent(Protocol):
    """Attributes DomoDatasetView_DefinitionManager reads from its parent view."""

    id: str
    auth: DomoAuth
