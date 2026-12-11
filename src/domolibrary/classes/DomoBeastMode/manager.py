"""DomoBeastModes manager for searching and listing beast modes.

Provides collection-level operations: get, search, get by dataset, get by card.
"""

from __future__ import annotations

__all__ = ["DomoBeastModes"]

from dataclasses import dataclass

from ...base.entities import DomoManager
from ...client.context import RouteContext
from ...routes import beastmode as beastmode_routes
from .core import DomoBeastMode


@dataclass
class DomoBeastModes(DomoManager):
    """Manager for searching and listing beast modes.

    Usage:
        bms = DomoBeastModes(auth=auth)
        every_bm = await bms.get()
        results = await bms.search(filters=filters)
        dataset_bms = await bms.get_by_dataset(dataset_id="abc-123")
        card_bms = await bms.get_by_card(card_id="456")
    """

    async def get(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoBeastMode]:
        """Get every beast mode in the instance.

        To narrow the list, use ``search``.

        Args:
            context: Optional RouteContext for request configuration

        Returns:
            List of DomoBeastMode instances
        """
        return await self.search(filters=None, context=context, **context_kwargs)

    async def search(
        self,
        filters: list[dict] | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoBeastMode]:
        """Search for beast modes with optional filters.

        Args:
            filters: Optional list of filter dictionaries
            context: Optional RouteContext for request configuration

        Returns:
            List of DomoBeastMode instances
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await beastmode_routes.search_beastmodes(
            auth=self.auth,
            filters=filters,
            context=context,
        )

        if not res.is_success:
            return []

        return [DomoBeastMode.from_dict(auth=self.auth, obj=bm) for bm in res.response]

    async def get_by_dataset(
        self,
        dataset_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoBeastMode]:
        """Get beast modes associated with a dataset.

        Searches all beast modes and filters for those linked to the given dataset.

        Args:
            dataset_id: The dataset ID to filter by
            context: Optional RouteContext for request configuration

        Returns:
            List of DomoBeastMode instances linked to the dataset
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await beastmode_routes.search_beastmodes(
            auth=self.auth,
            context=context,
        )

        if not res.is_success:
            return []

        all_bms = res.response
        filter_bms = [
            bm
            for bm in all_bms
            if any(
                link.get("resource", {}).get("type") == "DATA_SOURCE"
                and link.get("resource", {}).get("id") == dataset_id
                for link in bm.get("links", [])
            )
        ]

        return [DomoBeastMode.from_dict(auth=self.auth, obj=bm) for bm in filter_bms]

    async def get_by_card(
        self,
        card_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoBeastMode]:
        """Get beast modes associated with a card.

        Searches all beast modes and filters for those linked to the given card.

        Args:
            card_id: The card ID to filter by
            context: Optional RouteContext for request configuration

        Returns:
            List of DomoBeastMode instances linked to the card
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await beastmode_routes.search_beastmodes(
            auth=self.auth,
            context=context,
        )

        if not res.is_success:
            return []

        all_bms = res.response
        filter_bms = [
            bm
            for bm in all_bms
            if any(
                link.get("resource", {}).get("type") == "CARD"
                and link.get("resource", {}).get("id") == card_id
                for link in bm.get("links", [])
            )
        ]

        return [DomoBeastMode.from_dict(auth=self.auth, obj=bm) for bm in filter_bms]

    async def get_by_page(
        self,
        page_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoBeastMode]:
        """Get beast modes associated with a page.

        Retrieves all beast modes linked to cards on the given page.

        Args:
            page_id: The page ID to retrieve beast modes for
            context: Optional RouteContext for request configuration

        Returns:
            List of DomoBeastMode instances linked to cards on the page
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        raw_list = await beastmode_routes.get_page_beastmodes(
            page_id=page_id,
            auth=self.auth,
            context=context,
        )

        return [DomoBeastMode.from_dict(auth=self.auth, obj=bm) for bm in raw_list]
