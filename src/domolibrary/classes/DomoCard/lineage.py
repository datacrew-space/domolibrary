"""Lineage handler for Card entities."""

from __future__ import annotations

__all__ = ["DomoLineageLink_Card", "DomoLineage_Card"]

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
    register_lineage_link,
)

logger = get_colored_logger()


@register_lineage("DomoCard", "DomoCard_Default")
@dataclass
class DomoLineage_Card(DomoLineage):
    """Lineage handler for card entities.

    Overrides ``_resolve_publisher_entity`` to handle indirect publication:
    cards that are published as part of a page rather than directly.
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
        # Local import: DomoPage.lineage imports this module for DomoLineageLink_Card,
        # so a module-level import here closes a card <-> page lineage cycle.
        from ..DomoPage.lineage import DomoLineageLink_Page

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
        """Resolve publisher card, including indirect publication via pages.

        Resolution strategy:
        1. Try direct content-detail match (card published directly).
        2. Check if the publication contains PAGE entries.
        3. If pages exist, find which page contains the resolved (or matching)
           card and include it as an intermediate entity so the page appears
           in the lineage chain between publication and card.
        4. Match by card title when direct match is unavailable.
        5. Fall back to single-card-page heuristic when title match fails.

        Args:
            publication: DomoPublication from the publisher instance.
            publisher_auth: Auth for the publisher instance.
            subscriber_domain: Subscriber instance domain.
            context: Route context for API calls.

        Returns:
            PublisherResolution with the publisher card and any intermediate
            page entity.

        Raises:
            NotImplementedError: If indirect resolution hits App Studio content.
        """
        # --- 1. Try direct content-detail match ---
        direct = await super()._resolve_publisher_entity(
            publication=publication,
            publisher_auth=publisher_auth,
            subscriber_domain=subscriber_domain,
            context=context,
            **context_kwargs,
        )
        resolved_card = direct.entity

        # --- 2. Check if publication is page-based ---
        page_contents = [
            c for c in (publication.content or []) if c.entity_type == "PAGE"
        ]

        if not page_contents:
            # No pages in publication — return direct match as-is
            if resolved_card is not None:
                return direct

            # Check for App Studio pages
            app_contents = [
                c
                for c in (publication.content or [])
                if c.entity_type in {"APP", "APP_STUDIO_APP"}
            ]
            if app_contents:
                raise NotImplementedError(
                    "Indirect publication resolution for App Studio cards "
                    f"is not yet supported. Card: {self.parent.id}"
                )
            return PublisherResolution()

        # --- 3. Publication has pages — find the containing page ---
        subscriber_title = getattr(self.parent, "title", None)

        await logger.debug(
            f"Card {self.parent.id}: publication has {len(page_contents)} pages; "
            f"looking for containing page "
            f"(direct_match={'yes' if resolved_card else 'no'})"
        )

        for page_content in page_contents:
            publisher_page = await DomoPage.get_by_id(
                auth=publisher_auth,
                page_id=page_content.entity_id,
                context=context,
            )

            publisher_cards = await publisher_page.Layout.get_cards(
                context=context,
            )

            if not publisher_cards:
                continue

            page_content.entity = publisher_page

            # If direct match already resolved the card, check if it's on this page
            if resolved_card is not None:  # noqa: SIM102
                if any(str(c.id) == str(resolved_card.id) for c in publisher_cards):
                    await logger.debug(
                        f"Direct-matched card {resolved_card.id} found on "
                        f"page {publisher_page.id}"
                    )
                    return PublisherResolution(
                        entity=resolved_card,
                        intermediate_entities=[publisher_page],
                    )

            # Title match (covers both direct-miss and indirect scenarios)
            if subscriber_title:
                title_match = next(
                    (c for c in publisher_cards if c.title == subscriber_title),
                    None,
                )
                if title_match:
                    await logger.debug(
                        f"Title match: subscriber card '{subscriber_title}' "
                        f"→ publisher card {title_match.id} on page {publisher_page.id}"
                    )
                    return PublisherResolution(
                        entity=title_match,
                        intermediate_entities=[publisher_page],
                    )

            # Fallback: single-card page heuristic
            if len(publisher_cards) == 1:
                await logger.debug(
                    f"Single-card page heuristic: subscriber card {self.parent.id} "
                    f"→ publisher card {publisher_cards[0].id} on page {publisher_page.id}"
                )
                return PublisherResolution(
                    entity=publisher_cards[0],
                    intermediate_entities=[publisher_page],
                )

        # Pages exist but couldn't locate the card on any page
        if resolved_card is not None:
            await logger.debug(
                f"Direct-matched card {resolved_card.id} not found on any "
                f"publication page; returning without page intermediate"
            )
            return PublisherResolution(entity=resolved_card)

        await logger.warning(
            f"Card {self.parent.id} could not be matched to any publisher card "
            f"across {len(page_contents)} publication pages"
        )
        return PublisherResolution()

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


@register_lineage_link("CARD")
@dataclass
class DomoLineageLink_Card(DomoLineage_Link):
    async def get_entity(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context=None,
    ):
        """Get the entity associated with this lineage link."""
        # Local import: DomoCard.core -> card_default imports this module.
        from .core import DomoCard

        if context is None:
            context = RouteContext(
                session=session,
                debug_api=debug_api,
            )

        return await DomoCard.get_by_id(
            card_id=self.id,
            auth=self.auth,
            context=context,
        )
