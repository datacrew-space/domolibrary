"""Dataset manager for DomoCard."""

from __future__ import annotations

__all__ = ["DomoCard_DatasetsManager"]

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoManager
from ...client.context import RouteContext
from ...routes import card as card_routes
from ...utils import chunk_execution as dmce
from ..DomoDataset.core import DomoDataset

if TYPE_CHECKING:
    from .card_default import DomoCard_Default


@dataclass
class DomoCard_DatasetsManager(DomoManager):
    """Manager for datasets associated with a DomoCard.

    Provides access to all datasets used by a card through its datasources.
    Inherits from DomoManager to follow standard entity manager patterns.
    """

    auth: DomoAuth = field(repr=False)
    parent: DomoCard_Default = field(repr=False, default=None)
    datasets: list[Any] = field(default_factory=list, repr=False)

    async def get(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        parent_auth_retrieval_fn: Callable[[str], Any] | None = None,
        **context_kwargs,
    ) -> list[Any]:  # Returns list[DomoDataset]
        """Get all datasets associated with this card.

        This retrieves datasets from the card's datasources and returns
        DomoDataset instances for each one.

        Args:
            debug_api: Enable API debugging
            session: Optional httpx session for request reuse

        Returns:
            list[DomoDataset]: List of dataset objects associated with the card
        """
        context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=1,
            **context_kwargs,
        )
        # Get datasources from card metadata if not already loaded
        if not self.parent.raw.get("datasources"):
            # Reload card with datasources
            res = await card_routes.get_card_metadata(
                auth=self.auth,
                card_id=self.parent.id,
                optional_parts="datasources",
                context=context,
            )
            self.parent.raw = res.response

        datasources = self.parent.raw.get("datasources", [])

        if not datasources:
            return []

        # Get dataset IDs from datasources
        dataset_ids = [
            ds.get("dataSourceId") for ds in datasources if ds.get("dataSourceId")
        ]

        if not dataset_ids:
            return []

        # Fetch all datasets concurrently
        # Auto-enable publish check and lineage tracing when parent_auth_retrieval_fn is provided
        datasets = await dmce.gather_with_concurrency(
            *[
                DomoDataset.get_by_id(
                    auth=self.auth,
                    dataset_id=dataset_id,
                    check_if_published=bool(parent_auth_retrieval_fn),
                    parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                    context=context,
                )
                for dataset_id in dataset_ids
            ],
            n=60,
        )

        self.datasets = datasets
        return datasets
