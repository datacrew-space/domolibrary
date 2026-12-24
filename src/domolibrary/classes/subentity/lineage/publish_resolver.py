"""Shared utilities for resolving publish/subscription relationships.

This module centralizes the common pattern used by published entities:

1. On a **subscriber** instance, retrieve subscription summaries.
2. For each subscription, read the publication's manifest from the
   **publisher** instance.
3. Match a given subscriber-side entity (card, dataset, page, app) within the
   manifests; see ``publish_matching``.
"""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from ....auth.base import DomoAuth
from ....base.exceptions import DomoError
from ....client.context import RouteContext
from ....routes.publish import subscriptions as publish_routes_subscriptions
from ....utils.logging.colored_logger import get_colored_logger
from .publish_matching import fetch_manifest, match_in_manifest
from .publish_models import GapReason, LineageGap, PublisherMatch

ContentType = str  # e.g. "CARD", "DATA_SOURCE", "PAGE", "DATA_APP"

logger = get_colored_logger()


def call_auth_retrieval_fn(
    fn: Callable[..., Any], publisher_domain: str, **kwargs: Any
) -> Any:
    """Call a caller-supplied publisher auth function.

    The documented signature is ``fn(publisher_domain)``. Keyword arguments such
    as ``context`` are passed only when the function accepts them.

    Returns:
        Whatever ``fn`` returns: a ``DomoAuth`` or an awaitable of one.
    """
    parameters = inspect.signature(fn).parameters
    if not any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
        kwargs = {key: value for key, value in kwargs.items() if key in parameters}
    return fn(publisher_domain, **kwargs)


@dataclass
class PublishResolver:
    """Resolve subscriptions for subscriber-side entities."""

    subscriber_auth: DomoAuth
    parent_auth_retrieval_fn: Callable[[str, RouteContext], Any | Awaitable[Any]]
    session: httpx.AsyncClient | None = None
    debug_api: bool = False
    max_subscriptions_to_check: int | None = None
    gaps: list[LineageGap] = field(default_factory=list, init=False)
    """What the last search could not read."""
    match: PublisherMatch | None = field(default=None, init=False)
    """How the last search matched the entity, if it did."""

    async def _get_publisher_auth(
        self, publisher_domain: str, context: RouteContext, **context_kwargs: Any
    ) -> DomoAuth:
        context = RouteContext.build_context(
            context=context,
            session=self.session,
            debug_api=self.debug_api,
            debug_num_stacks_to_drop=3,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )
        """Get auth for the publisher instance, supporting sync or async callbacks."""
        auth_or_coro = call_auth_retrieval_fn(
            self.parent_auth_retrieval_fn,
            publisher_domain,
            context=context,
            **context_kwargs,
        )
        if inspect.isawaitable(auth_or_coro):
            return await auth_or_coro  # type: ignore[return-value]
        return auth_or_coro  # type: ignore[return-value]

    async def get_subscription_for_entity(  # noqa: C901
        self,
        *,
        entity_type: ContentType,
        subscriber_entity_id: str,
        entity_name: str | None = None,
        context: RouteContext | None = None,
        **context_kwargs: Any,
    ) -> dict[str, Any]:
        """Find the subscription that delivered the given subscriber entity.

        A match by Domo ID returns at once. A match by name is returned only
        when one publisher object matches across every subscription read.
        Without ``entity_name`` only Domo IDs are matched.

        Returns:
            Raw subscription summary dict from the API. Callers should hydrate
            this into a DomoSubscription instance in the classes layer.
        """
        if not self.parent_auth_retrieval_fn:
            raise ValueError(
                "parent_auth_retrieval_fn is required to resolve subscriptions. "
                "This function should accept a publisher_domain and return DomoAuth "
                "for that instance (sync or async)."
            )

        self.gaps = []
        self.match = None
        by_name: dict[tuple[str, str], dict[str, Any]] = {}
        unproven: PublisherMatch | None = None
        unproven_publication = ""

        def skipped(reason: GapReason, detail: str) -> None:
            self.gaps.append(
                LineageGap(reason, entity_type, str(subscriber_entity_id), detail)
            )

        context = RouteContext.build_context(
            context=context,
            session=self.session,
            debug_api=self.debug_api,
            debug_num_stacks_to_drop=2,
            parent_class=self.__class__.__name__,
        )

        summaries_res = await publish_routes_subscriptions.get_subscription_summaries(
            auth=self.subscriber_auth,
            context=context,
        )

        if not summaries_res.is_success or not summaries_res.response:
            raise ValueError(
                f"Failed to retrieve subscriptions for instance "
                f"{self.subscriber_auth.domo_instance}"
            )

        subscriptions_checked = 0
        total_subscriptions = len(summaries_res.response)
        target_id = str(subscriber_entity_id)

        await logger.debug(
            f"Found {total_subscriptions} subscriptions",
            extra={
                "entity_type": entity_type,
                "subscriber_entity_id": subscriber_entity_id,
                "subscriber_instance": self.subscriber_auth.domo_instance,
                "total_subscriptions": total_subscriptions,
            },
        )

        for summary in summaries_res.response:
            if (
                self.max_subscriptions_to_check is not None
                and subscriptions_checked >= self.max_subscriptions_to_check
            ):
                await logger.debug(
                    f"Reached max subscriptions limit ({self.max_subscriptions_to_check}), stopping search",
                    extra={"max_subscriptions": self.max_subscriptions_to_check},
                )
                skipped(
                    GapReason.SEARCH_LIMIT,
                    f"stopped after {subscriptions_checked} of "
                    f"{total_subscriptions} subscriptions",
                )
                break

            subscription_id = summary.get("subscriptionId")
            publication_id = summary.get("publicationId")
            # A summary describes this instance's own subscription.
            subscriber_domain = (
                summary.get("subscriberDomain")
                or f"{self.subscriber_auth.domo_instance}.domo.com"
            )
            publisher_domain = summary.get("publisherDomain")

            if not subscription_id or not publication_id or not publisher_domain:
                skipped(
                    GapReason.INCOMPLETE_RESPONSE,
                    f"subscription summary {subscription_id or publication_id} "
                    "lacks an ID or a domain",
                )
                continue

            subscriptions_checked += 1

            sub_idx = (
                self.max_subscriptions_to_check
                if self.max_subscriptions_to_check
                else total_subscriptions
            )
            await logger.debug(
                f"Checking subscription {subscriptions_checked}/{sub_idx}: {subscription_id} - {publisher_domain}",
                extra={
                    "subscription_id": subscription_id,
                    "publisher_domain": publisher_domain,
                    "publication_id": publication_id,
                    "subscription_number": subscriptions_checked,
                },
            )

            publisher_auth = None

            try:
                publisher_auth = await self._get_publisher_auth(
                    publisher_domain, context=context
                )
            except DomoError as exc:  # pragma: no cover - best effort logging
                await logger.warning(
                    f"Unable to fetch auth for publisher {publisher_domain}: {exc}",
                    extra={
                        "publisher_domain": publisher_domain,
                        "error": str(exc),
                        "error_type": type(exc).__name__,
                    },
                )
                skipped(
                    GapReason.NO_PUBLISHER_AUTH,
                    f"subscription {subscription_id}: {exc}",
                )
                continue
            except (
                ValueError,
                KeyError,
                LookupError,
            ) as exc:  # pragma: no cover - auth lookup failure
                await logger.warning(
                    f"Auth credentials not found for publisher {publisher_domain}: {exc}",
                    extra={
                        "publisher_domain": publisher_domain,
                        "error": str(exc),
                        "error_type": type(exc).__name__,
                    },
                )
                skipped(
                    GapReason.NO_PUBLISHER_AUTH,
                    f"subscription {subscription_id}: {exc}",
                )
                continue

            if not publisher_auth:
                skipped(
                    GapReason.NO_PUBLISHER_AUTH,
                    f"no auth for {publisher_domain} (subscription {subscription_id})",
                )
                continue

            found_summary = {**summary, "subscriberDomain": subscriber_domain}
            try:
                manifest = await fetch_manifest(
                    publisher_auth=publisher_auth,
                    publication_id=publication_id,
                    subscriber_domain=subscriber_domain,
                    context=context,
                )
                match = await match_in_manifest(
                    manifest,
                    entity_type=entity_type,
                    subscriber_id=target_id,
                    subscriber_name=entity_name,
                    publisher_auth=publisher_auth,
                    context=context,
                )
            except DomoError as exc:
                await logger.warning(
                    f"Unable to fetch subscriber content details for {subscription_id}: {exc}",
                    extra={
                        "subscription_id": subscription_id,
                        "error": str(exc),
                        "error_type": type(exc).__name__,
                    },
                )
                skipped(
                    GapReason.REQUEST_REFUSED,
                    f"association rows of subscription {subscription_id}: {exc}",
                )
                continue

            if match.method == "domo_id" and match.publisher_id:
                return await self._found(entity_type, target_id, found_summary, match)

            if match.method == "name":
                for candidate in match.candidates:
                    by_name.setdefault((publisher_domain, candidate), found_summary)
            if match.unread or (match.method == "domo_id"):
                unproven, unproven_publication = match, publication_id

        if len(by_name) == 1 and unproven is None:
            (_, publisher_id), found_summary = next(iter(by_name.items()))
            return await self._found(
                entity_type,
                target_id,
                found_summary,
                PublisherMatch(publisher_id, "name", (publisher_id,)),
            )
        if len(by_name) > 1:
            skipped(
                GapReason.AMBIGUOUS_MATCH,
                "publisher objects "
                + ", ".join(sorted(x for _, x in by_name))
                + " all match it",
            )
        elif unproven is not None:
            self.gaps.append(unproven.gap(entity_type, target_id, unproven_publication))

        # No subscription found
        if self.max_subscriptions_to_check:
            raise ValueError(
                f"Entity {subscriber_entity_id} (type {entity_type}) is not part of "
                f"any subscription after checking {subscriptions_checked} "
                f"subscriptions. Try increasing max_subscriptions_to_check "
                f"(currently {self.max_subscriptions_to_check})."
            )

        raise ValueError(
            f"Entity {subscriber_entity_id} (type {entity_type}) is not part of any "
            f"subscription after checking all {subscriptions_checked} subscriptions."
        )

    async def _found(
        self,
        entity_type: ContentType,
        entity_id: str,
        summary: dict[str, Any],
        match: PublisherMatch,
    ) -> dict[str, Any]:
        self.match = match
        await logger.info(
            f"Found {entity_type} {entity_id} in subscription "
            f"{summary['subscriptionId']} by {match.method}"
        )
        return summary
