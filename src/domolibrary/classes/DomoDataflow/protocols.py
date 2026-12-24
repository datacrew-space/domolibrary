"""Protocol types for DomoDataflow helpers.

Used to avoid runtime imports and TYPE_CHECKING blocks.
"""

from __future__ import annotations

from typing import Protocol

from ...auth.base import DomoAuth


class DomoDataflowProtocol(Protocol):
    """Structural interface for DomoDataflow instances."""

    auth: DomoAuth
    id: str | int
    version_id: int | None
    version_number: int | None
    raw: dict | None
