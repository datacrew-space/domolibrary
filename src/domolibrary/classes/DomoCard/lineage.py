"""Lineage handler for Card entities."""

from __future__ import annotations

__all__ = ["DomoLineage_Card"]

from dataclasses import dataclass
from typing import Any

import httpx

from ...auth.base import DomoAuth
from ...client.context import RouteContext
from ...routes.datacenter import core as datacenter_routes_core
from ...utils import chunk_execution as dmce
from ...utils.logging.colored_logger import get_colored_logger
from ..DomoPage.core import DomoPage
from ..subentity.lineage.base import DomoLineage, PublisherResolution, register_lineage
from ..subentity.lineage.lineage_link import (
    DomoLineage_Link,
    _get_lineage_link_class,
)
from ..subentity.lineage.links import DomoLineageLink_Page

logger = get_colored_logger()


@register_lineage("DomoCard", "DomoCard_Default")
@dataclass
class DomoLineage_Card(DomoLineage):
    """Lineage handler for card entities.

    Overrides ``_resolve_publisher_entity`` to show the published page a card
    was delivered on.
    """

    async def _get_immediate_lineage(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        max_depth: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Get the card's immediate upstream dependencies (its datasets)."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await datacenter_routes_core.get_lineage_upstream(
            auth=self.parent.auth,
            entity_type=self.parent_type,
            entity_id=self.parent.id,
            max_depth=max_depth,
            traverse_up=True,
            traverse_down=False,
            context=context,
        )

        if return_raw:
            return res

        async def _get_entity_from_dict(obj):
            link_cls = _get_lineage_link_class(obj["type"])
            link = link_cls.from_dict(lineage_api_obj=obj, auth=self.auth)
            link.entity = await link.get_entity(context=context)
            return link

        return list(
            await dmce.gather_with_concurrency(
                *[
                    _get_entity_from_dict(obj)
                    for obj in res.response.values()
                    if str(obj["id"]) != str(self.parent.id)
                ],
                n=10,
            )
        )

    async def _get_immediate_dependents(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Get the card's immediate dependents (pages containing this card).

        Delegates to DomoCard_PageManager.get() which uses the card metadata API
        for more reliable page discovery than the datacenter lineage API.
        """
        if self.parent.Pages is None:
            return []

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        pages = await self.parent.Pages.get(context=context)

        return [
            DomoLineageLink_Page(
                id=str(page.id),
                auth=self.auth,
                entity=page,
                _type=None,
                dependencies=[],
                dependents=[],
            )
            for page in pages
        ]

    async def _resolve_publisher_entity(
        self,
        *,
        publication,
        publisher_auth: DomoAuth,
        subscriber_domain: str,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> PublisherResolution:
        """Match the publisher card, and find the published page that holds it.

        The manifest lists cards delivered on a page as well as cards published
        on their own, so the card is matched there. The page, when a published
        page holds the matched card, sits between publication and card.

        Args:
            publication: DomoPublication from the publisher instance.
            publisher_auth: Auth for the publisher instance.
            subscriber_domain: Subscriber instance domain.
            context: Route context for API calls.
        """
        resolution = await super()._resolve_publisher_entity(
            publication=publication,
            publisher_auth=publisher_auth,
            subscriber_domain=subscriber_domain,
            context=context,
            **context_kwargs,
        )
        card = resolution.entity
        if card is None:
            return resolution

        for page_content in publication.content or []:
            if page_content.entity_type != "PAGE":
                continue
            publisher_page = await DomoPage.get_by_id(
                auth=publisher_auth,
                page_id=page_content.entity_id,
                context=context,
            )
            publisher_cards = await publisher_page.Layout.get_cards(context=context)
            page_content.entity = publisher_page
            if any(str(c.id) == str(card.id) for c in publisher_cards):
                resolution.intermediate_entities = [publisher_page]
                break

        return resolution

    def validate_datasources(self) -> dict[str, Any]:
        """Validate that this card has at most one datasource.

        CustomApp/EnterpriseApp cards (identified by having a datastore_id) are allowed
        to have multiple datasources. Regular cards should have at most one.

        Returns:
            Dictionary with validation results:
            - valid: bool - True if card has valid datasource count
            - datasource_count: int - Number of datasources
            - is_custom_app: bool - True if card is part of CustomApp/EnterpriseApp
            - violation: dict | None - Violation details if invalid, None otherwise
        """
        # Count DATA_SOURCE items in lineage
        datasource_count = sum(1 for item in self.lineage if item.type == "DATA_SOURCE")

        # Check if card is part of CustomApp/EnterpriseApp
        # Cards with datastore_id are CustomApp/EnterpriseApp cards
        is_custom_app = bool(getattr(self.parent, "datastore_id", None))

        # CustomApp/EnterpriseApp cards can have multiple datasources
        # Regular cards should have at most one
        max_allowed = float("inf") if is_custom_app else 1
        is_valid = datasource_count <= max_allowed

        result = {
            "valid": is_valid,
            "datasource_count": datasource_count,
            "is_custom_app": is_custom_app,
            "violation": None,
        }

        if not is_valid:
            # Use entity_name property if available
            if hasattr(self.parent, "entity_name"):
                card_name = self.parent.entity_name
            else:
                card_name = (
                    getattr(self.parent, "title", None)
                    or getattr(self.parent, "name", None)
                    or str(self.parent.id)
                )

            result["violation"] = {
                "card_id": self.parent.id,
                "card_name": card_name,
                "datasource_count": datasource_count,
                "max_allowed": max_allowed,
                "datasources": [
                    {
                        "id": item.id,
                        "name": (
                            item.entity.entity_name
                            if item.entity and hasattr(item.entity, "entity_name")
                            else (
                                getattr(item.entity, "name", item.id)
                                if item.entity
                                else item.id
                            )
                        ),
                    }
                    for item in self.lineage
                    if item.type == "DATA_SOURCE"
                ],
            }

        return result
