"""Lineage handlers for Publication and Subscription entities."""

from __future__ import annotations

__all__ = [
    "DomoLineageLink_Publication",
    "DomoLineageLink_Subscription",
    "DomoLineage_Everywhere",
    "DomoLineage_Publication",
    "DomoLineage_Subscription",
]

import inspect
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity
from ...base.exceptions import ClassError
from ...client.context import RouteContext
from ...utils import chunk_execution as dmce
from ...utils.logging.colored_logger import get_colored_logger
from ..subentity.lineage.base import DomoLineage, register_lineage
from ..subentity.lineage.lineage_link import (
    DomoLineage_Link,
    _get_lineage_link_class,
    _map_entity_type,
    register_lineage_link,
)

logger = get_colored_logger()

# Importing any module of this package imports `.core` first (see `__init__`), so
# DomoPublication and DomoSubscription are registered by the time a link needs them.
# `.core` imports this module for its lineage helper, so it is looked up in the
# entity registry rather than imported.


@register_lineage_link("PUBLICATION")
@dataclass
class DomoLineageLink_Publication(DomoLineage_Link):
    async def get_entity(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context=None,
    ):
        """Get the entity associated with this lineage link."""
        if context is None:
            context = RouteContext(
                session=session,
                debug_api=debug_api,
            )

        return await self.entity_by_id(
            entity_id=self.id, auth=self.auth, context=context
        )

    @staticmethod
    async def entity_by_id(
        entity_id: str, auth: DomoAuth, context: RouteContext | None = None
    ) -> Any:
        """Fetch the DomoPublication, for callers below the classes layer."""
        return await DomoEntity._entity_dispatch_registry["PUBLICATION"].get_by_id(
            publication_id=entity_id,
            auth=auth,
            context=context,
        )


@register_lineage_link("SUBSCRIPTION")
@dataclass
class DomoLineageLink_Subscription(DomoLineage_Link):
    async def get_entity(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context=None,
    ):
        """Get the entity associated with this lineage link."""
        if context is None:
            context = RouteContext(
                session=session,
                debug_api=debug_api,
            )

        return await DomoEntity._entity_dispatch_registry["SUBSCRIPTION"].get_by_id(
            subscription_id=self.id,
            auth=self.auth,
            context=context,
        )

    @staticmethod
    def entity_from_dict(auth: DomoAuth, obj: dict) -> Any:
        """Build a DomoSubscription, for callers below the classes layer."""
        return DomoEntity._entity_dispatch_registry["SUBSCRIPTION"].from_dict(
            auth=auth, parent_publication=None, obj=obj
        )


@dataclass
class DomoLineage_Everywhere(DomoLineage, ABC):
    """Base class for lineage handlers that manage content collections.

    Provides property-based access to categorized lineage links (datasets, cards, pages).
    Used by both Publication and Subscription lineage handlers.

    Important Conceptual Model:
    - For Publication: datasets/cards/pages are the INPUTS (what was published)
    - For Subscription: datasets/cards/pages are the INPUTS from publication
    - Federated entities in subscriber instance are DOWNSTREAM/CHILDREN of subscription
      (created as a result of subscription, not part of lineage chain)

    Properties filter self.lineage (list of DomoLineageLink objects) by type:
    - datasets: Links with type="DATA_SOURCE" (or legacy "DATASET")
    - cards: Links with type="CARD"
    - pages: Links with type="PAGE"
    - unsorted: Links with unrecognized types
    """

    @property
    def datasets(self) -> list[Any]:
        """Get dataset links from lineage.

        Returns:
            List of DomoLineageLink objects with type DATA_SOURCE (or legacy DATASET)
        """
        if not self.lineage:
            return []
        return [
            link for link in self.lineage if link.type in ("DATA_SOURCE", "DATASET")
        ]

    @property
    def cards(self) -> list[Any]:
        """Get card links from lineage.

        Returns:
            List of DomoLineageLink objects with type CARD
        """
        if not self.lineage:
            return []
        return [link for link in self.lineage if link.type == "CARD"]

    @property
    def pages(self) -> list[Any]:
        """Get page links from lineage.

        Returns:
            List of DomoLineageLink objects with type PAGE
        """
        if not self.lineage:
            return []
        return [link for link in self.lineage if link.type == "PAGE"]

    @property
    def unsorted(self) -> list[Any]:
        """Get links with unrecognized types from lineage.

        Returns:
            List of DomoLineageLink objects that don't match known types
        """
        if not self.lineage:
            return []
        known_types = {
            "DATA_SOURCE",
            "DATASET",
            "CARD",
            "PAGE",
            "PUBLICATION",
            "SUBSCRIPTION",
        }
        return [link for link in self.lineage if link.type not in known_types]

    @abstractmethod
    async def get(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        parent_auth: DomoAuth = None,
        parent_auth_retrieval_fn: Callable | None = None,
        max_depth: int = 100,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get lineage for the entity - must be implemented by subclasses."""
        ...


@register_lineage("DomoPublication")
@dataclass
class DomoLineage_Publication(DomoLineage_Everywhere):
    """Lineage handler for publication entities.

    The parent is the publication entity this lineage is based off of (not a dependency).
    Publications contain multiple entities (datasets, cards, pages).
    """

    async def _get_content_item_lineage(
        self,
        pc,  # DomoEntity - publication content item
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get lineage for a single publication content item.

        Args:
            pc: Publication content entity
            session: HTTP session for API calls
            debug_api: Enable API debugging
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            Lineage list for the content item

        Note:
            All publication content types (Card, Dataset, Page, AppStudio) extend
            DomoEntity_w_Lineage, so they are guaranteed to have Lineage support.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        # Fetch the entity instance - all publication content types have Lineage
        await pc.get_entity(context=context)

        # If the entity is a page, fetch its full lineage (includes cards)
        # This ensures page->card relationships are available when building the graph
        # We call Lineage.get() which populates entity.Lineage.lineage for graph building
        if pc.entity.__class__.__name__ == "DomoPage":  # noqa: SIM102
            if hasattr(pc.entity, "Lineage") and pc.entity.Lineage:
                await pc.entity.Lineage.get(
                    session=session,
                    debug_api=debug_api,
                    context=context,
                    **context_kwargs,
                )

        # Get the immediate lineage (list of DomoLineage_Link objects)
        return await pc.entity.Lineage._get_immediate_lineage(
            session=session,
            debug_api=debug_api,
            context=context,
            **context_kwargs,
        )

    async def get(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        parent_auth: DomoAuth = None,
        parent_auth_retrieval_fn: Callable | None = None,
        max_depth: int = 100,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get lineage for all content items in the publication.

        Orchestrates fetching lineage for each content item and categorizing the results.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        if not self.parent:
            raise ClassError(
                message="Parent must be set. Use from_parent() to create lineage with a parent.",
                cls_instance=self,
            )

        # Ensure content is loaded - if not already populated, refetch the publication
        if not self.parent.content:
            refreshed_pub = await type(self.parent).get_by_id(
                publication_id=self.parent.id,
                auth=self.parent.auth,
                context=context,
            )
            self.parent.content = refreshed_pub.content

        if return_raw:
            return self.parent.content

        # Gather lineage for all content items concurrently
        lineage = await dmce.gather_with_concurrency(
            *[
                self._get_content_item_lineage(
                    pc=pc,
                    context=context,
                )
                for pc in self.parent.content
                if pc
            ],
            n=10,
        )

        # Flatten the list of lists and filter out None values
        result = [ele for sublist in lineage if sublist for ele in sublist]

        # Cache the result for future use
        # Properties (datasets, cards, pages) will filter self.lineage by type
        self.lineage = result
        return result


@register_lineage("DomoSubscription")
@dataclass
class DomoLineage_Subscription(DomoLineage_Everywhere):
    """Lineage handler for subscription entities.

    Provides categorized access to subscription content via datasets, cards, pages properties.

    Conceptual Model:
    - self.lineage contains: [publication_link] + target_entity_upstream_lineage
    - datasets/cards/pages properties categorize items from lineage chain
    - These represent INPUTS to the publication (what was published)
    - Federated entities in subscriber instance are DOWNSTREAM/CHILDREN of subscription:
      * They are created as a result of the subscription
      * They depend ON the subscription (not part of subscription's upstream lineage)
      * They should be accessed via subscription.get_federated_entities() (if needed)
    """

    @property
    def parent_publication(self):
        """Get the parent publication entity from the subscription.

        Returns:
            DomoPublication entity if available in lineage
        """
        if not self.lineage:
            return None

        # First item in lineage is the publication link
        for link in self.lineage:
            if link.type == "PUBLICATION" and link.entity:
                return link.entity

        return None

    @property
    def content(self):
        """Get the publication content items (what was published/publication inputs).

        Returns:
            List of publication content items (PAGE, CARD, DATASET, etc.) that are
            INPUTS to the publication (what was published).

        Note:
            These are NOT the federated entities in the subscriber instance.
            Federated subscriber entities are DOWNSTREAM/CHILDREN of the subscription
            and should be accessed separately if needed.
        """
        pub = self.parent_publication
        if not pub:
            return []

        # If publication has lineage populated, return it (content items only)
        if hasattr(pub, "Lineage") and pub.Lineage and pub.Lineage.lineage:
            return pub.Lineage.lineage

        # Otherwise return raw content
        return getattr(pub, "content", [])

    async def get(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        max_depth: int = 100,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        publisher_auth = parent_auth
        if not publisher_auth and parent_auth_retrieval_fn:
            auth_or_coro = parent_auth_retrieval_fn(self.parent.publisher_domain)
            if inspect.isawaitable(auth_or_coro):
                publisher_auth = await auth_or_coro
            else:
                publisher_auth = auth_or_coro

        if not publisher_auth:
            raise ClassError(
                cls_instance=self.parent,
                message=(
                    "parent_auth (publisher auth) is required to resolve "
                    "subscription lineage."
                ),
            )

        publication = await self.parent.get_parent_publication(
            parent_auth=publisher_auth,
            parent_auth_retrieval_fn=parent_auth_retrieval_fn,
            context=context,
            **context_kwargs,
        )

        if return_raw:
            return publication.raw

        publication_link = DomoLineageLink_Publication(
            auth=publisher_auth,
            id=str(publication.id),
            entity=publication,
            _type="PUBLICATION",
            dependents=[],
            dependencies=[],
        )

        # Get publication content as dependencies (just the published items, not their lineage)
        # These are INPUTS to the publication (what was published)
        # Note: Federated entities in subscriber are DOWNSTREAM/CHILDREN (not in this lineage)
        publication_content_links = await publication.Lineage.get(
            session=session,
            debug_api=debug_api,
            return_raw=False,
            parent_auth=publisher_auth,
            parent_auth_retrieval_fn=parent_auth_retrieval_fn,
            max_depth=1,  # Just content items, not their dependencies
            context=context,
            **context_kwargs,
        )

        # Store content as publication dependencies (will be augmented with publisher entity if resolved)
        publication_link.dependencies = list(publication_content_links)

        # For the subscriber entity, get the matching publisher entity and its lineage
        # This is the entity we actually care about (not all publication content)
        subscriber_entity = self.parent.raw.get(
            "_subscriber_entity"
        )  # May be set by caller
        target_card_lineage = []
        publisher_entity_link = None

        if subscriber_entity:
            # Get the publisher entity that matches our subscriber entity.
            # Direct (published dataset/page) and indirect (card on a published
            # page) federation are both resolved by the publication itself.
            publisher_entity = await publication.get_publisher_entity_for_subscriber(
                subscriber_entity=subscriber_entity,
                subscriber_domain=self.parent.subscriber_domain,
                include_indirect=True,
                context=context,
            )

            if publisher_entity:
                # Get ONLY this entity's lineage (not all publication content)
                target_card_lineage = await publisher_entity.Lineage.get(
                    session=session,
                    debug_api=debug_api,
                    return_raw=False,
                    max_depth=max_depth,
                    context=context,
                    **context_kwargs,
                )

                link_type = _map_entity_type(publisher_entity.entity_type)

                # The entity's lineage already holds its own node, wired to its
                # direct dependencies. Build one only if the API omitted it.
                publisher_entity_link = next(
                    (
                        link
                        for link in target_card_lineage
                        if str(link.id) == str(publisher_entity.id)
                        and link.type == link_type
                    ),
                    None,
                )
                if publisher_entity_link is None:
                    link_cls = _get_lineage_link_class(link_type)
                    publisher_entity_link = link_cls(
                        auth=publisher_auth,
                        id=str(publisher_entity.id),
                        entity=publisher_entity,
                        _type=None,
                        dependencies=[],
                        dependents=[],
                    )

        # If we resolved a publisher entity, attach it to publication dependencies and lineage list
        if publisher_entity_link:
            # The publication's content can already include the publisher entity.
            publication_link.dependencies = self._merge_lineage_links(
                [publisher_entity_link], publication_link.dependencies
            )

        # Return subscription → publication → publisher entity → publisher lineage
        # This represents the lineage CHAIN, not the federated children in subscriber
        # Federated entities are DOWNSTREAM (created by subscription) and not included here
        self.lineage = self._merge_lineage_links(
            [publication_link],
            [publisher_entity_link] if publisher_entity_link else [],
            target_card_lineage,
        )

        # Properties (datasets, cards, pages) filter self.lineage by type automatically
        return list(self.lineage)
