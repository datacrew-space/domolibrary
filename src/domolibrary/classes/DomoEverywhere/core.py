from __future__ import annotations

import datetime as dt
import inspect
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, ClassVar

import httpx

from ...auth.base import DomoAuth
from ...base import (
    exceptions as dmde,
)
from ...base.base import DomoEnumMixin
from ...base.entities import DomoEntity_w_Lineage, DomoManager
from ...client import response as rgd
from ...client.context import RouteContext
from ...routes.publish import content as publish_routes_content
from ...routes.publish import publications as publish_routes_publications
from ...routes.publish import subscriptions as publish_routes_subscriptions
from ...routes.publish.exceptions import GET_Publish_Error
from ...utils import chunk_execution as dmce
from ..DomoAppStudio import core as dmas_core
from ..DomoCard import core as dmac_core
from ..DomoDataset import core as dmds_core
from ..DomoPage import core as dmpg_core
from ..DomoPage.core import DomoPage
from .lineage import DomoLineage_Publication

__all__ = [
    "DomoEverywhere",
    "DomoPublication",
    "DomoPublication_Content",
    "DomoPublication_Content_Enum",
    "DomoPublication_UnexpectedContentType",
    "DomoSubscription",
    "DomoSubscription_NoParent",
    "DomoSubscription_NoParentAuth",
]


def _build_route_context(
    owner: object,
    context: RouteContext | None,
    context_kwargs: dict[str, Any],
) -> RouteContext:
    """Build the route context for a method on a publication entity.

    Args:
        owner: The entity whose method is calling a route; its class name
            becomes the context's ``parent_class``.
        context: An explicit context; when given it is used as is.
        context_kwargs: Extra context settings (for example ``debug_api``).

    Returns:
        The context to pass to the route.
    """
    base_context = RouteContext.build_context(
        parent_class=owner.__class__.__name__,
        **context_kwargs,
    )
    return RouteContext.build_context(context=context or base_context)


class DomoSubscription_NoParentAuth(dmde.ClassError):
    """Raised when a subscription has no parent-instance auth to reach its publication."""

    def __init__(self, cls_instance: Any) -> None:
        """Build the error for a subscription that lacks parent auth.

        Args:
            cls_instance: The subscription that needs parent auth.
        """
        super().__init__(
            cls_instance=cls_instance,
            entity_id="subscription_id",
            message="must pass parent_auth or parent_auth_retrieval_fn which returns an instance of auth given self",
        )


class DomoSubscription_NoParent(dmde.ClassError):
    """Raised when a subscription's parent publication cannot be retrieved."""

    def __init__(self, cls_instance: Any) -> None:
        """Build the error for a subscription with no retrievable parent.

        Args:
            cls_instance: The subscription whose parent publication is missing.
        """
        super().__init__(
            cls_instance=cls_instance,
            entity_id="subscription_id",
            message="unable to retrieve parent publication",
        )


class DomoPublication_Content_Enum(DomoEnumMixin, Enum):
    """Maps a publication content type name to the entity class that models it."""

    from .. import (
        DomoAppStudio as dmas,
    )
    from .. import (
        DomoCard as dmac,
    )
    from .. import (
        DomoDataset as dmds,
    )
    from .. import (
        DomoPage as dmpg,
    )

    CARD = dmac_core.DomoCard
    DATASET = dmds_core.DomoDataset
    DATA_APP = dmas_core.DomoAppStudio
    PAGE = dmpg_core.DomoPage


@dataclass
class DomoPublication_Content:
    """A piece of publisher content (card, dataset, page, data app) in a publication."""

    auth: DomoAuth

    content_id: str
    entity_type: str
    entity_id: str
    entity_domain: str
    is_v2: bool
    is_direct_content: bool

    created_dt: dt.datetime
    updated_dt: dt.datetime = None

    subscriber_content_id: str = None
    subscriber_insance: str = None

    entity: Any = field(repr=False, default=None)
    parent: Any = field(repr=False, default=None)

    @classmethod
    def from_dict(
        cls, auth: DomoAuth, obj: dict[str, Any], parent: Any = None
    ) -> DomoPublication_Content:
        """Build publication content from a publication ``children`` entry.

        Args:
            auth: Authenticated Domo session.
            obj: One entry of the publication's ``children`` list.
            parent: The owning publication, if known.

        Returns:
            The publication content entity.
        """
        entity_type = obj.get("content").get("type")
        return cls(
            auth=auth,
            content_id=obj["id"],
            entity_id=obj.get("content").get("domoObjectId"),
            entity_domain=obj.get("content").get("domain"),
            is_v2=obj.get("isV2"),
            created_dt=(
                dt.datetime.fromtimestamp(obj["created"] / 1000)
                if obj["created"]
                else None
            ),
            updated_dt=(
                dt.datetime.fromtimestamp(obj.get("content").get("updated") / 1000)
                if obj.get("content").get("updated")
                else None
            ),
            is_direct_content=obj.get("useDirectContent"),
            parent=parent,
            entity_type=entity_type,
            # None for a type the library does not model, such as ORG_TEMPLATE.
            entity=(
                DomoPublication_Content_Enum[entity_type].value
                if entity_type in DomoPublication_Content_Enum.__members__
                else None
            ),
        )

    async def get_entity(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> Any:
        """Get the entity behind this publication content.

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The publisher-side entity (card, dataset, page, or data app).
        """
        if self.entity_type not in DomoPublication_Content_Enum.__members__:
            raise DomoPublication_UnexpectedContentType(
                cls_instance=self, content_type=self.entity_type
            )
        if not self.entity:
            self.entity = DomoPublication_Content_Enum[self.entity_type].value

        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        self.entity = await self.entity.get_entity_by_id(
            auth=self.auth,
            entity_id=self.entity_id,
            context=context,
        )

        return self.entity

    def to_api_json(self) -> dict[str, Any]:
        """Serialize this content for a publish create/update request body.

        Returns:
            The content descriptor expected by the publish API.
        """
        return {
            "domain": self.entity_domain,
            "domoObjectId": self.entity_id,
            "customerId": self.entity_domain,
            "type": self.entity_type,
        }


class DomoPublication_UnexpectedContentType(dmde.ClassError):
    """Raised when a publication holds a content type the library does not model."""

    def __init__(self, cls_instance: Any, content_type: str) -> None:
        """Build the error for an unexpected content type.

        Args:
            cls_instance: The publication that holds the content.
            content_type: The unrecognized content type name.
        """
        super().__init__(
            cls_instance=cls_instance,
            message=f"DomoPublication_Instantiation: Unexpected content type {content_type}",
        )


@dataclass
class DomoPublication(DomoEntity_w_Lineage):
    """A Domo Everywhere publication: content a publisher sends to subscribers."""

    entity_type: ClassVar[str] = "PUBLICATION"

    name: str = None
    description: str = None
    is_v2: bool = None
    created_dt: dt.datetime = None

    updated_dt: dt.datetime = None

    subscriptions: list[DomoSubscription] = None

    content: list[DomoPublication_Content] = None

    def __post_init__(self) -> None:
        """Attach the publication lineage helper."""
        self.Lineage = DomoLineage_Publication.from_parent(parent=self, auth=self.auth)

    def _generate_subscriptions(
        self, subscription_authorizations_ls: list[dict[str, Any]], auth: DomoAuth
    ) -> None:
        """Populate ``subscriptions`` from the publication's subscription authorizations.

        Args:
            subscription_authorizations_ls: The ``subscriptionAuthorizations`` entries.
            auth: Authenticated Domo session.
        """
        self.subscriptions = [
            DomoSubscription.from_dict(auth=auth, obj=sub, parent_publication=self)
            for sub in subscription_authorizations_ls
        ]

    def _generate_content(
        self, children_ls: list[dict[str, Any]]
    ) -> list[DomoPublication_Content]:
        """Populate ``content`` from the publication's ``children``.

        Args:
            children_ls: The ``children`` entries of the publication.

        Returns:
            The generated content list.
        """
        self.content = [
            DomoPublication_Content.from_dict(auth=self.auth, obj=child, parent=self)
            for child in children_ls
        ]

        return self.content

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]) -> DomoPublication:
        """Build a publication from an API payload.

        Args:
            auth: Authenticated Domo session.
            obj: The publication payload.

        Returns:
            The publication entity, with subscriptions and content populated.
        """
        domo_pub = cls(
            id=obj["id"],
            name=obj["name"],
            description=obj["description"],
            created_dt=(
                dt.datetime.fromtimestamp(obj["created"] / 1000)
                if obj["created"]
                else None
            ),
            updated_dt=(
                dt.datetime.fromtimestamp(obj.get("content").get("updated") / 1000)
                if obj.get("content").get("updated")
                else None
            ),
            is_v2=obj["isV2"],
            auth=auth,
            raw=obj,
        )

        if (
            obj.get("subscriptionAuthorizations")
            and len(obj.get("subscriptionAuthorizations")) > 0
        ):
            domo_pub._generate_subscriptions(
                subscription_authorizations_ls=obj["subscriptionAuthorizations"],
                auth=auth,
            )

        if obj.get("children") and len(obj.get("children")) > 0:
            domo_pub._generate_content(obj["children"])

        return domo_pub

    @classmethod
    async def get_by_id(
        cls,
        publication_id: str,
        auth: DomoAuth,
        return_raw: bool = False,
        timeout_seconds: int = 10,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> DomoPublication | rgd.ResponseGetData:
        """Get a publication by ID.

        Args:
            publication_id: Publication ID.
            auth: Authenticated Domo session.
            return_raw: If True, return the raw response instead of an entity.
            timeout_seconds: Request timeout in seconds.
            debug_api: Enable API debug logging.
            debug_num_stacks_to_drop: Stack frames to drop in debug output.
            session: Optional shared HTTP client.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The publication, or the raw response when ``return_raw`` is True.
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await publish_routes_publications.get_publication_by_id(
            auth=auth,
            publication_id=publication_id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

        if return_raw:
            return res

        return cls.from_dict(auth=auth, obj=res.response)

    @classmethod
    async def get_entity_by_id(
        cls, entity_id: str, **kwargs: Any
    ) -> DomoPublication | rgd.ResponseGetData:
        """Get a publication by ID (generic entity entry point).

        Args:
            entity_id: Publication ID.
            **kwargs: Forwarded to ``get_by_id``.

        Returns:
            The publication, or the raw response when ``return_raw`` is True.
        """
        return await cls.get_by_id(publication_id=entity_id, **kwargs)

    @property
    def display_url(self) -> str:
        """URL of this publication's details page in the Domo admin UI."""
        return f"https://{self.auth.domo_instance}.domo.com/admin/domo-everywhere/publications/details?id={self.id}"

    async def get_content_details(
        self,
        subscriber_domain: str,  # must include .domo.com
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Map this publication's content to the subscriber's copies.

        Sets ``subscriber_content_id`` and ``subscriber_insance`` on each content item.

        Args:
            subscriber_domain: Subscriber instance domain; ``.domo.com`` is appended if missing.
            debug_api: Enable API debug logging.
            debug_num_stacks_to_drop: Stack frames to drop in debug output.
            session: Optional shared HTTP client.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The content-details response.
        """
        if not subscriber_domain.lower().endswith(".domo.com"):
            subscriber_domain = f"{subscriber_domain}.domo.com"

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await publish_routes_content.get_subscriber_content_details(
            auth=self.auth,
            publication_id=self.id,
            subscriber_instance=subscriber_domain,
            context=context,
        )

        publication_content = self.content

        for content in publication_content:
            subscriber_obj = next(
                (
                    subscriber_obj
                    for subscriber_obj in res.response
                    if subscriber_obj["publisherObjectId"] == content.entity_id
                    and subscriber_obj["contentType"] == content.entity_type
                ),
                None,
            )
            if subscriber_obj is not None:
                content.subscriber_content_id = subscriber_obj["subscriberObjectId"]
                content.subscriber_insance = subscriber_obj["subscriberDomain"]

        self.content = publication_content

        return res

    async def get_publisher_entity_for_subscriber(  # noqa: C901
        self,
        subscriber_entity: Any,  # DomoEntity_w_Lineage
        subscriber_domain: str,
        *,
        include_indirect: bool = True,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> Any:  # DomoCard, DomoDataset, DomoPage
        """Get publisher entity with automatic direct/indirect resolution.

        Handles:
        - Direct publication (entity in publication content)
        - Indirect publication (cards on published pages)
        - Multi-page publications
        - App Studio caveats

        Observed on one publisher/subscriber pair, unverified elsewhere: the
        association rows came back with an empty ``subscriberObjectId``, so
        matching on it finds nothing.

        Args:
            subscriber_entity: Subscriber-side entity
            subscriber_domain: Subscriber instance domain
            include_indirect: Enable indirect resolution (cards on pages)
            context: Route context
            **context_kwargs: Additional context args

        Returns:
            Publisher entity or None if not found

        Raises:
            NotImplementedError: If App Studio indirect resolution attempted
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        # Check cache first
        cache_key = f"{subscriber_entity.entity_type}:{subscriber_entity.id}"
        cache = self.raw.setdefault("_indirect_resolution_cache", {})

        if cache_key in cache:
            return cache[cache_key]

        # Get content mapping
        res = await self.get_content_details(
            subscriber_domain=subscriber_domain,
            context=context,
        )

        # Try direct match (normalize dataset content type aliases)
        normalized_entity_type = (subscriber_entity.entity_type or "").upper()
        acceptable_content_types = {normalized_entity_type}
        # entity_type is now consistently "DATA_SOURCE" (not "DATASET"),
        # but the API may return either value, so accept both aliases
        if normalized_entity_type in ("DATA_SOURCE", "DATASET"):
            acceptable_content_types.update({"DATA_SOURCE", "DATASET"})

        direct_match = next(
            (
                row
                for row in res.response
                if str(row["subscriberObjectId"]) == str(subscriber_entity.id)
                and (row.get("contentType") or "").upper() in acceptable_content_types
            ),
            None,
        )

        if direct_match:
            # Direct publication - simple case
            publisher_obj_id = direct_match["publisherObjectId"]

            publisher_entity = await subscriber_entity.get_entity_by_id(
                entity_id=publisher_obj_id, auth=self.auth
            )

            cache[cache_key] = publisher_entity
            return publisher_entity

        # No direct match - try indirect resolution if enabled
        if not include_indirect:
            return None

        if subscriber_entity.entity_type != "CARD":
            # Only cards can be indirectly published (via pages)
            return None

        # Find PAGE entries in publication
        page_contents = [c for c in self.content if c.entity_type == "PAGE"]

        if not page_contents:
            # Check for App Studio content
            app_contents = [
                c for c in self.content if c.entity_type in {"APP", "APP_STUDIO_APP"}
            ]
            if app_contents:
                # TODO(#XXX): Implement App Studio card resolution
                raise NotImplementedError(
                    f"Indirect publication resolution for App Studio cards is not yet supported.\n"
                    f"Card: {subscriber_entity.id}\n"
                    f"App Studio content: {[f'{c.entity_type}:{c.entity_id}' for c in app_contents]}\n"
                    f"See GitHub issue for tracking."
                )
            return None

        # Prefer mapping by subscriber page IDs when resolving cards
        subscriber_page_ids: list[str] = []
        if subscriber_entity.Lineage:
            try:
                dependents = await subscriber_entity.Lineage._get_immediate_dependents(
                    context=context
                )
                for link in dependents:
                    if link.type != "PAGE":
                        continue
                    if link.entity is None:
                        link.entity = await link.get_entity(context=context)
                    if link.entity:
                        subscriber_page_ids.append(str(link.entity.id))
            except dmde.DomoError:
                subscriber_page_ids = []

        # If we know subscriber pages, narrow to matching published pages
        page_mappings = []
        if subscriber_page_ids:
            page_mappings = [
                row
                for row in res.response
                if row.get("contentType") == "PAGE"
                and str(row.get("subscriberObjectId")) in subscriber_page_ids
            ]

        if page_mappings:
            for row in page_mappings:
                publisher_page = await DomoPage.get_by_id(
                    auth=self.auth,
                    page_id=row.get("publisherObjectId"),
                    context=context,
                )

                publisher_cards = await publisher_page.Layout.get_cards(context=context)

                if not publisher_cards:
                    continue

                # Store cards on page for graph building (enables Page→Card edges)
                if publisher_page.Layout:
                    publisher_page.Layout.cards = publisher_cards

                # Store page entity in content for graph building
                page_content_match = next(
                    (
                        c
                        for c in page_contents
                        if str(c.entity_id) == str(row.get("publisherObjectId"))
                    ),
                    None,
                )
                if page_content_match:
                    page_content_match.entity = publisher_page

                # Match by title (reliable for cards)
                matching_card = next(
                    (c for c in publisher_cards if c.title == subscriber_entity.title),
                    None,
                )

                if matching_card:
                    cache[cache_key] = matching_card
                    return matching_card

                # Fallback: single-card page heuristic
                if len(publisher_cards) == 1:
                    cache[cache_key] = publisher_cards[0]
                    return publisher_cards[0]

        # Fallback: Search each published page for the card (legacy heuristic)
        for page_content in page_contents:
            publisher_page = await DomoPage.get_by_id(
                auth=self.auth,
                page_id=page_content.entity_id,
                context=context,
            )

            publisher_cards = await publisher_page.Layout.get_cards(context=context)

            if not publisher_cards:
                continue

            # Store cards on page for graph building (enables Page→Card edges)
            if publisher_page.Layout:
                publisher_page.Layout.cards = publisher_cards

            # Store page entity in content for graph building
            page_content.entity = publisher_page

            # Match by title (reliable for cards)
            matching_card = next(
                (c for c in publisher_cards if c.title == subscriber_entity.title),
                None,
            )

            if matching_card:
                cache[cache_key] = matching_card
                return matching_card

            # Fallback: single-card page heuristic
            if len(publisher_cards) == 1:
                cache[cache_key] = publisher_cards[0]
                return publisher_cards[0]

        # No matching card found
        return None

    @classmethod
    async def create_publication(
        cls,
        auth: DomoAuth,
        name: str,
        content_ls: list[DomoPublication_Content],
        subscription_ls: list[DomoSubscription],
        unique_id: str | None = None,
        description: str | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> DomoPublication:
        """Create a publication.

        Args:
            auth: Authenticated Domo session (the publisher).
            name: Publication name.
            content_ls: Content to publish.
            subscription_ls: Subscribers to publish to.
            unique_id: Optional publication ID; a UUID is generated if omitted.
            description: Optional description.
            debug_api: Enable API debug logging.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The created publication.
        """
        if not isinstance(subscription_ls, list):
            subscription_ls = [subscription_ls]

        domain_ls = []
        content_json_ls = []
        for sub in subscription_ls:
            domain_ls.append(sub.subscriber_domain)
        for content_item in content_ls:
            content_json_ls.append(content_item.to_api_json())

        unique_id = unique_id or str(uuid.uuid4())

        body = publish_routes_publications.generate_publish_body(
            url=f"{auth.domo_instance}.domo.com",
            sub_domain_ls=domain_ls,
            content_ls=content_json_ls,
            name=name,
            unique_id=unique_id,
            description=description or "",
            is_new=True,
        )

        context = RouteContext.build_context(
            context=context,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await publish_routes_publications.create_publish_job(
            auth=auth,
            body=body,
            context=context,
        )

        return cls.from_dict(auth=auth, obj=res.response)

    async def revoke_subscription_auth(
        self,
        auth: DomoAuth = None,
        subscription_id: str | None = None,
        subscription: DomoSubscription | None = None,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> None:
        """Revoke a subscription's authorization (not yet supported).

        Args:
            auth: Authenticated Domo session; defaults to this publication's.
            subscription_id: Subscription ID; defaults to ``subscription.id``.
            subscription: Subscription to revoke.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Raises:
            NotImplementedError: Always; no revoke route exists yet.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        # Note: This function may not have a direct route implementation
        # It would need to be implemented based on the available API endpoints
        auth = auth or self.auth
        subscription_id = subscription_id or subscription.id

        # This is a placeholder implementation - would need actual API route
        raise NotImplementedError("revoke_subscription_auth route not yet implemented")

    async def update_publication(
        self,
        content_ls: list[DomoPublication_Content] | None = None,
        description: str | None = None,
        name: str | None = None,
        subscription_ls: list[DomoSubscription] | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Update this publication.

        Args:
            content_ls: New content list.
            description: New description; keeps the current one if omitted.
            name: New name; keeps the current one if omitted.
            subscription_ls: New subscriber list.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The update response.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        # Use the actual available route
        if not isinstance(subscription_ls, list) and subscription_ls:
            subscription_ls = [subscription_ls]

        domain_ls = []
        content_json_ls = []

        if subscription_ls:
            for sub in subscription_ls:
                domain_ls.append(sub.subscriber_domain)

        if content_ls:
            for content_item in content_ls:
                content_json_ls.append(content_item.to_api_json())

        body = publish_routes_publications.generate_publish_body(
            url=f"{self.auth.domo_instance}.domo.com",
            sub_domain_ls=domain_ls,
            content_ls=content_json_ls,
            name=name or self.name,
            unique_id=self.id,
            description=description or self.description,
            is_new=False,
        )

        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await publish_routes_publications.update_publish_job(
            auth=self.auth,
            publication_id=self.id,
            body=body,
            context=context,
        )

        return res  # noqa: RET504

    async def get_card_union(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's card union.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_card_union(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_app_collections(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's Domo App collections.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_app_collections(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_app_templates(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's Domo App templates.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_app_templates(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_card_calc_dspub_map(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's card calculation to data source publication map.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_card_calc_dspub_map(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_doc_preview_metadata(
        self,
        data_file_id: str,
        revision_id: str,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's doc card preview metadata.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            data_file_id: ID of the doc card's data file.
            revision_id: Revision of the data file.
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_doc_preview_metadata(
            auth=self.auth,
            publication_id=self.id,
            data_file_id=data_file_id,
            revision_id=revision_id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_doc_preview_file(
        self,
        data_file_id: str,
        revision_id: str,
        image_type: str,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's doc card preview file.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            data_file_id: ID of the doc card's data file.
            revision_id: Revision of the data file.
            image_type: Preview image type.
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_doc_preview_file(
            auth=self.auth,
            publication_id=self.id,
            data_file_id=data_file_id,
            revision_id=revision_id,
            image_type=image_type,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_card_union_v2(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's card union (v2 path).

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_card_union_v2(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_chart_color_palettes(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's chart color palettes.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_chart_color_palettes(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_orchestration_entity(
        self,
        entity_type: str,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's content orchestration entity.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            entity_type: Content entity type to orchestrate.
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_orchestration_entity(
            auth=self.auth,
            publication_id=self.id,
            entity_type=entity_type,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_custom_map(
        self,
        custom_map_name: str,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's custom map.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            custom_map_name: Name of the custom map.
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_custom_map(
            auth=self.auth,
            publication_id=self.id,
            custom_map_name=custom_map_name,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_custom_roles(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's custom roles.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_custom_roles(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_datasource(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's data source info.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_datasource(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_shared_beastmode_map(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's data source shared Beast Mode map.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_shared_beastmode_map(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_beastmode_templates(
        self,
        data_source_id: str,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's Beast Mode templates of a data source.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            data_source_id: ID of the data source.
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishContent_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_beastmode_templates(
            auth=self.auth,
            publication_id=self.id,
            data_source_id=data_source_id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_email_configs(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's email configuration.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_email_configs(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_embed_content(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's embed content details.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_embed_content(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_file_details(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's file details.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_file_details(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_file(
        self,
        data_file_id: str,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's data file.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            data_file_id: ID of the data file.
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_file(
            auth=self.auth,
            publication_id=self.id,
            data_file_id=data_file_id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_filter_view(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's filter view.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_filter_view(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_form_definition(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's form definition.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_form_definition(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_org_templates(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's org templates.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_org_templates(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_page(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's page (with layout).

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_publication_page(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_page_embed(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's page embed details.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_page_embed(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_page_navigations(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's page navigations.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_page_navigations(
            auth=self.auth,
            publication_id=self.id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_variable_definition(
        self,
        content_type: str,
        content_id: str,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's variable definition of a piece of content.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            content_type: Type of the publication content.
            content_id: ID of the publication content.
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_variable_definition(
            auth=self.auth,
            publication_id=self.id,
            content_type=content_type,
            content_id=content_id,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_status(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's status.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishStatus_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_publications.get_publication_status_by_id(
            auth=self.auth,
            pub_id=self.id,
            context=context,
        )

    async def get_history(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this publication's history.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishStatus_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_publications.get_publication_history(
            auth=self.auth,
            publication_id=self.id,
            context=context,
        )


@dataclass
class DomoSubscription(DomoEntity_w_Lineage):
    """A subscription: an instance that a publication is sent to."""

    entity_type: ClassVar[str] = "SUBSCRIPTION"

    id: str
    publication_id: str
    subscriber_domain: str
    publisher_domain: str
    parent_publication: DomoPublication = field(repr=False, default=None)
    created_dt: dt.datetime | None = None
    _name: str | None = field(repr=False, default=None)

    def __post_init__(self) -> None:
        """Run the base entity initialisation."""
        super().__post_init__()

    @classmethod
    def from_dict(
        cls, auth: DomoAuth, obj: dict[str, Any], parent_publication: Any = None
    ) -> DomoSubscription:
        """Build a subscription from an API payload.

        Args:
            auth: Authenticated Domo session.
            obj: The subscription payload.
            parent_publication: The owning publication, if known.

        Returns:
            The subscription entity.
        """
        return cls(
            auth=auth,
            id=obj.get("id") or obj.get("subscriptionId"),
            publication_id=obj["publicationId"],
            subscriber_domain=obj.get("domain") or obj.get("subscriberDomain"),
            publisher_domain=obj.get("publisherDomain"),
            created_dt=(
                (dt.datetime.fromtimestamp(obj.get("created") / 1000))
                if obj.get("created")
                else None
            ),
            _name=obj.get("name"),  # Extract name from API if available
            raw=obj,
            parent_publication=parent_publication,
        )

    @property
    def name(self) -> str:
        """Get subscription name.

        Priority:
        1. Name from API response (if available)
        2. Parent publication name (no extra API call if already loaded)
        3. Fallback to "Subscription"
        """
        # First check if API provided a name
        if self._name:
            return self._name
        # Fall back to parent publication name if available (no extra API call)
        if self.parent_publication and hasattr(self.parent_publication, "name"):
            return self.parent_publication.name
        # Final fallback
        return "Subscription"

    @property
    def display_url(self) -> str:
        """URL of the subscriptions page in the Domo admin UI."""
        return f"https://{self.auth.domo_instance}.domo.com/admin/domo-everywhere/subscriptions"

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        subscription_id: str,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> DomoSubscription | rgd.ResponseGetData:
        """Get a subscription by ID.

        Args:
            auth: Authenticated Domo session.
            subscription_id: Subscription ID.
            return_raw: If True, return the raw response instead of an entity.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The subscription, or the raw response when ``return_raw`` is True.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        # Domo answers 405 to a GET of a single subscription, so read it from
        # the list.
        res = await publish_routes_subscriptions.get_subscription_summaries(
            auth=auth,
            context=context,
        )
        summary = next(
            (row for row in res.response if row["subscriptionId"] == subscription_id),
            None,
        )
        if summary is None:
            raise GET_Publish_Error(
                res=res, message=f"subscription {subscription_id} not found"
            )
        res.response = summary

        if return_raw:
            return res

        return cls.from_dict(auth=auth, obj=res.response)

    @classmethod
    async def get_entity_by_id(
        cls, entity_id: str, auth: DomoAuth, **kwargs: Any
    ) -> DomoSubscription | rgd.ResponseGetData:
        """Get a subscription by ID (generic entity entry point).

        Args:
            entity_id: Subscription ID.
            auth: Authenticated Domo session.
            **kwargs: Forwarded to ``get_by_id``.

        Returns:
            The subscription, or the raw response when ``return_raw`` is True.
        """
        return await cls.get_by_id(subscription_id=entity_id, auth=auth, **kwargs)

    async def get_parent_publication(
        self,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> DomoPublication:
        """Get the publication this subscription belongs to.

        Args:
            parent_auth: Auth for the publisher instance.
            parent_auth_retrieval_fn: Callable returning publisher auth given the
                publisher domain (sync or async); used when ``parent_auth`` is omitted.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The parent publication (also stored on ``parent_publication``).

        Raises:
            DomoSubscription_NoParentAuth: If no publisher auth can be resolved.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        if not parent_auth and parent_auth_retrieval_fn:
            auth_or_coro = parent_auth_retrieval_fn(self.publisher_domain)
            if inspect.isawaitable(auth_or_coro):
                parent_auth = await auth_or_coro  # type: ignore[assignment]
            else:
                parent_auth = auth_or_coro

        if not parent_auth:
            raise DomoSubscription_NoParentAuth(self)

        self.parent_publication = await DomoPublication.get_by_id(
            publication_id=self.publication_id,
            auth=parent_auth,
            context=context,
        )

        return self.parent_publication

    async def get_content_details(
        self,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[DomoPublication_Content]:
        """Map the parent publication's content to this subscriber's copies.

        Args:
            parent_auth: Auth for the publisher instance.
            parent_auth_retrieval_fn: Callable returning publisher auth given the
                publisher domain; used when ``parent_auth`` is omitted.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The publication content, updated with subscriber-side IDs.

        Raises:
            DomoSubscription_NoParent: If the parent publication cannot be retrieved.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        if not self.parent_publication:
            await self.get_parent_publication(
                parent_auth=parent_auth,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                context=context,
            )

        if not self.parent_publication:
            raise DomoSubscription_NoParent(self)

        publication_content = self.parent_publication.content

        res = await publish_routes_content.get_subscriber_content_details(
            auth=self.parent_publication.auth,
            publication_id=self.publication_id,
            subscriber_instance=self.subscriber_domain,
            context=context,
        )

        for content in publication_content:
            subscriber_obj = next(
                (
                    subscriber_obj
                    for subscriber_obj in res.response
                    if subscriber_obj["publisherObjectId"] == content.entity_id
                    and subscriber_obj["contentType"] == content.entity_type
                ),
                None,
            )
            if subscriber_obj is not None:
                content.subscriber_content_id = subscriber_obj["subscriberObjectId"]
                content.subscriber_insance = subscriber_obj["subscriberDomain"]

        # Return the updated publication content
        return publication_content

    async def get_with_share(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this subscription together with its share.

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        return await publish_routes_subscriptions.get_subscription_with_share(
            auth=self.auth,
            subscription_id=self.id,
            context=context,
        )

    async def get_share(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this subscription's share.

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        return await publish_routes_subscriptions.get_subscription_share(
            auth=self.auth,
            subscription_id=self.id,
            context=context,
        )

    async def get_share_groups(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the groups this subscription is shared with.

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        return await publish_routes_subscriptions.get_subscription_share_groups(
            auth=self.auth,
            subscription_id=self.id,
            context=context,
        )


@dataclass
class DomoEverywhere(DomoManager):
    """Instance-wide Domo Everywhere access: publications, subscriptions, invites.

    A Manager of publications: ``get`` returns this instance's publications.
    """

    publications: list[DomoPublication] = field(default=None)

    subscriptions: list[DomoSubscription] = field(default=None)

    invitations: list[dict[str, Any]] = field(default=None)

    async def get(
        self,
        search_term: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[DomoPublication] | rgd.ResponseGetData:
        """Get this instance's publications (same as ``get_publications``).

        ``get`` lists publications, not subscriptions or invites: a publication
        is the entity this instance owns and shares out, and it is the first
        list the class caches. Subscriptions and invites keep their own
        ``get_subscriptions`` / ``get_subscription_invitations`` methods.

        Args:
            search_term: Optional text to filter publications by.
            return_raw: If True, return the raw search response.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The publications (also stored on ``publications``), or the raw
            response when ``return_raw`` is True.
        """
        return await self.get_publications(
            search_term=search_term,
            return_raw=return_raw,
            context=context,
            **context_kwargs,
        )

    async def get_publications(
        self,
        search_term: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[DomoPublication] | rgd.ResponseGetData:
        """Get this instance's publications.

        Args:
            search_term: Optional text to filter publications by.
            return_raw: If True, return the raw search response.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The publications (also stored on ``publications``), or the raw
            response when ``return_raw`` is True.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        res = await publish_routes_publications.search_publications(
            auth=self.auth,
            search_term=search_term,
            context=context,
        )

        if return_raw:
            return res

        self.publications = await dmce.gather_with_concurrency(
            n=60,
            *[  # noqa: B026
                DomoPublication.get_by_id(
                    publication_id=obj.get("id"), auth=self.auth, context=context
                )
                for obj in res.response
            ],
        )
        return self.publications

    async def search_publications(
        self,
        search_term: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[DomoPublication] | rgd.ResponseGetData:
        """Search this instance's publications (alias of ``get_publications``).

        Args:
            search_term: Optional text to filter publications by.
            return_raw: If True, return the raw search response.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The publications, or the raw response when ``return_raw`` is True.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        res = await self.get_publications(
            search_term=search_term,
            return_raw=return_raw,
            context=context,
        )

        return res  # noqa: RET504

    async def get_subscriptions(
        self,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> list[DomoSubscription] | rgd.ResponseGetData:
        """Get this instance's subscription summaries.

        Args:
            return_raw: If True, return the raw summaries response.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The subscriptions (also stored on ``subscriptions``), or the raw
            response when ``return_raw`` is True.
        """

        self.subscriptions = []

        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        res = await publish_routes_subscriptions.get_subscription_summaries(
            auth=self.auth,
            context=context,
        )

        if return_raw:
            return res

        for sub in res.response:
            domo_sub = DomoSubscription.from_dict(auth=self.auth, obj=sub)

            if sub in self.subscriptions:
                continue
            self.subscriptions.append(domo_sub)

        return self.subscriptions

    async def get_subscription_invitations(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get this instance's pending subscription invitations.

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response (its payload is also stored on ``invitations``).
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        res = await publish_routes_subscriptions.get_subscription_invitations(
            auth=self.auth,
            context=context,
        )

        self.invitations = res.response

        return res

    async def accept_invite_by_id(
        self,
        subscription_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> Any:
        """Accept a subscription invitation.

        Args:
            subscription_id: ID of the subscription invitation.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The response payload on HTTP 200, otherwise None.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        res = await publish_routes_subscriptions.accept_invite_by_id(
            auth=self.auth,
            subscription_id=subscription_id,
            context=context,
        )

        if res.status == 200:
            return res.response
        return None

    async def get_subscription_invite_counts(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Count subscription invites (``/subscription/invites/counts``).

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.get_subscription_invite_counts(
            auth=self.auth,
            context=context,
        )

    async def get_subscription_summary_counts(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Count subscription summaries (``/subscription/summaries/counts``).

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.get_subscription_summary_counts(
            auth=self.auth,
            context=context,
        )

    async def list_all_subscriptions(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """List every subscription on this instance.

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.list_all_subscriptions(
            auth=self.auth,
            context=context,
        )

    async def list_subscription_invites(
        self,
        limit: int | None = None,
        offset: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """List subscription invites.

        Args:
            limit: Optional page size.
            offset: Optional page offset.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.list_subscription_invites(
            auth=self.auth,
            limit=limit,
            offset=offset,
            context=context,
        )

    async def count_subscription_invites(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Count subscription invites (``/subscriptions/invites/counts``).

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.count_subscription_invites(
            auth=self.auth,
            context=context,
        )

    async def list_public_subscription_invites(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """List public subscription invites.

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.list_public_subscription_invites(
            auth=self.auth,
            context=context,
        )

    async def get_subscription_status(
        self,
        package_publication_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get subscription status for a package publication.

        Args:
            package_publication_id: Package publication ID.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.get_subscription_status(
            auth=self.auth,
            package_publication_id=package_publication_id,
            context=context,
        )

    async def list_subscription_summaries(
        self,
        limit: int | None = None,
        offset: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """List subscription summaries.

        Args:
            limit: Optional page size.
            offset: Optional page offset.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.list_subscription_summaries(
            auth=self.auth,
            limit=limit,
            offset=offset,
            context=context,
        )

    async def count_subscription_summaries(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Count subscription summaries (``/subscriptions/summaries/counts``).

        Args:
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.count_subscription_summaries(
            auth=self.auth,
            context=context,
        )

    async def get_subscription_summaries_by_pub_id(
        self,
        pub_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the subscription summaries of one publication.

        Args:
            pub_id: Publication ID.
            context: Optional pre-built route context.
            **context_kwargs: Extra context overrides.

        Returns:
            The API response.
        """
        base_context = RouteContext.build_context(
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        context = RouteContext.build_context(context=context or base_context)

        return await publish_routes_subscriptions.get_subscription_summaries_by_pub_id(
            auth=self.auth,
            pub_id=pub_id,
            context=context,
        )

    async def get_page_associations(
        self,
        timeout_seconds: int = 10,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the page associations for the publisher.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            timeout_seconds: Request timeout in seconds.
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_Publish_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_content.get_page_associations(
            auth=self.auth,
            timeout_seconds=timeout_seconds,
            context=context,
        )

    async def get_publication_status(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the publication status.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishStatus_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_publications.get_publication_status(
            auth=self.auth,
            context=context,
        )

    async def get_publications_status(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the publications status.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishStatus_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_publications.get_publications_status(
            auth=self.auth,
            context=context,
        )

    async def get_all_publications_status(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the status of all publications.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishStatus_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_publications.get_all_publications_status(
            auth=self.auth,
            context=context,
        )

    async def get_publication_summary_counts(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> rgd.ResponseGetData:
        """Get the publication summary counts.

        The response body is returned untouched (its shape has not been
        verified against a live instance).

        Args:
            context: Optional route context.
            **context_kwargs: Extra context settings (for example ``debug_api``).

        Returns:
            The route response.

        Raises:
            GET_PublishStatus_Error: If Domo returns a non-2xx response.
        """
        context = _build_route_context(self, context, context_kwargs)

        return await publish_routes_publications.get_publication_summary_counts(
            auth=self.auth,
            context=context,
        )
