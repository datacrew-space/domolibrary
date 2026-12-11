"""Protocol types for the DomoCard managers.

Each manager names only the parent attributes it uses, so the managers do not
import ``card_default`` (which imports the managers).
"""

from __future__ import annotations

__all__ = [
    "DomoCardDatasetsLoader",
    "DomoCardDatasetsParent",
    "DomoCardDefinitionParent",
    "DomoCardOwnerParent",
    "DomoCardPageParent",
    "DomoCardParent",
]

from typing import Any, Protocol

from ...auth.base import DomoAuth
from ...client.context import RouteContext
from .access_controller import DomoCardAccessController


class DomoCardDatasetsLoader(Protocol):
    """The part of DomoCard_DatasetsManager that the definition manager calls."""

    async def get(self, *, context: RouteContext | None = None) -> list[Any]: ...


class DomoCardParent(Protocol):
    """Attributes every card manager reads from its parent card."""

    id: str
    auth: DomoAuth


class DomoCardDatasetsParent(DomoCardParent, Protocol):
    """Parent attributes used by DomoCard_DatasetsManager."""

    raw: dict[str, Any]


class DomoCardDefinitionParent(DomoCardParent, Protocol):
    """Parent attributes used by DomoCard_DefinitionManager."""

    Datasets: DomoCardDatasetsLoader | None


class DomoCardOwnerParent(DomoCardParent, Protocol):
    """Parent attributes used by DomoCard_OwnerManager."""

    Access: DomoCardAccessController | None
    owners: list[Any]


class DomoCardPageParent(DomoCardParent, Protocol):
    """Parent attributes used by DomoCard_PageManager."""

    pages: list[Any]
