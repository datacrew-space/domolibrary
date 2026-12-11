"""Federation connection mixin for DomoLineage.

Handles connecting federated entities to their publisher counterparts:
- Dataset federation: walk DS → SUBSCRIPTION → PUBLICATION → DS
- Card federation: walk through subscription chain to find publisher card
- Page federation: walk through child cards' subscriptions to find publisher page

Extracted from base.py for separation of concerns.
"""

from __future__ import annotations

from collections.abc import Callable

import httpx

from ....auth.base import DomoAuth
from ....base.exceptions import DomoError
from ....client.context import RouteContext
from ....utils.logging.colored_logger import get_colored_logger
from .lineage_link import (
    DomoLineage_Link,
    _get_lineage_link_class,
)

logger = get_colored_logger()


class DomoLineage_FederationMixin:
    """Federation connection methods for DomoLineage.

    Provides methods for linking subscriber entities to their publisher
    counterparts via subscription/publication chains.

    This mixin is mixed into DomoLineage in base.py.
    """

    @staticmethod
    def _extract_publisher_dataset_id(entity) -> str | None:
        """Extract publisher dataset ID from a federated entity's raw metadata."""
        raw = getattr(entity, "raw", None) or {}
        # Direct field
        pub_id = raw.get("federatedDatasetId")
        if pub_id:
            return str(pub_id)
        # Nested in federation dict
        fed = raw.get("federation") or {}
        pub_id = fed.get("dataSourceId") or fed.get("datasetId")
        if pub_id:
            return str(pub_id)
        # Nested in federationData dict
        fed_data = raw.get("federationData") or {}
        pub_id = fed_data.get("sourceDatasetId") or fed_data.get("dataSourceId")
        if pub_id:
            return str(pub_id)
        return None

    async def _connect_federated_entities(  # noqa: C901
        self,
        lineage: list[DomoLineage_Link],
        *,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Link federated entities to their publisher counterparts.

        Connects subscriber → publisher for datasets, cards, and pages:
        1. Datasets: walk DS → SUBSCRIPTION → PUBLICATION → DS
        2. Cards: walk through subscription chain to find publisher card
        3. Pages: walk through child cards' subscriptions to find publisher page
        """
        link_by_id: dict[str, DomoLineage_Link] = {
            str(link.id): link for link in lineage
        }

        # Include the root entity (self.parent) in link_by_id if not already
        # present — datacenter lineage returns upstream nodes but omits the
        # root itself, so pages/cards that are the query anchor need to be
        # added for the card/page connection phase.
        if self.parent and str(self.parent.id) not in link_by_id:
            root_link = self._ensure_root_in_lineage(lineage, link_by_id)
            if root_link:
                lineage.append(root_link)
                link_by_id[str(root_link.id)] = root_link

        # --- Phase 1: Connect federated datasets ---
        unresolved: list[DomoLineage_Link] = []

        for link in lineage:
            entity = link.entity
            if entity is None or link.type != "DATA_SOURCE":
                continue
            if not getattr(entity, "is_federated", False):
                continue

            pub_ds_id = self._extract_publisher_dataset_id(entity)
            if not pub_ds_id:
                pub_ds_id = self._trace_subscription_chain(link, "DATA_SOURCE")

            if pub_ds_id and pub_ds_id in link_by_id:
                self._add_direct_link(link, link_by_id[pub_ds_id])
            else:
                unresolved.append(link)

        if unresolved and (parent_auth or parent_auth_retrieval_fn):
            for link in unresolved:
                entity = link.entity
                entity_lineage = getattr(entity, "Lineage", None)
                if entity_lineage is None:
                    continue

                try:
                    fed_links = await entity_lineage.get_federated_lineage(
                        parent_auth=parent_auth,
                        parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                        session=session,
                        debug_api=debug_api,
                        context=context,
                        **context_kwargs,
                    )
                except (DomoError, ValueError, LookupError) as e:
                    # ValueError/LookupError: no auth for the publisher instance.
                    await logger.warning(
                        f"Failed to trace federation for dataset {link.id}: "
                        f"{type(e).__name__}: {e}"
                    )
                    continue

                if not fed_links:
                    continue

                lineage = self._merge_lineage_links(lineage, fed_links)
                link_by_id = {str(lk.id): lk for lk in lineage}

                pub_ds_id = self._trace_subscription_chain(link, "DATA_SOURCE")
                if pub_ds_id and pub_ds_id in link_by_id:
                    self._add_direct_link(link, link_by_id[pub_ds_id])

        # --- Phase 2: Connect federated cards and pages via subscription chains ---
        # Rebuild link_by_id after phase 1 may have mutated lineage
        link_by_id = {str(lk.id): lk for lk in lineage}
        self._connect_cards_and_pages(lineage, link_by_id)

        return lineage

    def _connect_cards_and_pages(
        self,
        lineage: list[DomoLineage_Link],
        link_by_id: dict[str, DomoLineage_Link],
    ) -> None:
        """Walk subscription chains to connect subscriber cards/pages to publisher counterparts."""

        for link in lineage:
            if link.type != "SUBSCRIPTION":
                continue

            pub_entities = self._collect_publication_entities(link)
            if not pub_entities:
                continue

            sub_entities = self._collect_subscriber_entities(link, link_by_id)

            # Connect cards: subscriber CARD → publisher CARD
            for sub_card in sub_entities.get("CARD", []):
                for pub_card in pub_entities.get("CARD", []):
                    self._add_direct_link(sub_card, pub_card)

            # Connect pages: subscriber PAGE → publisher PAGE
            for sub_page in sub_entities.get("PAGE", []):
                for pub_page in pub_entities.get("PAGE", []):
                    self._add_direct_link(sub_page, pub_page)

    def _collect_publication_entities(
        self, subscription_link: DomoLineage_Link
    ) -> dict[str, list[DomoLineage_Link]]:
        """From a SUBSCRIPTION link, walk SUB → PUB and collect publisher entities by type.

        For cards: walks PUB → PAGE → CARD since cards are published as part of pages.
        """
        result: dict[str, list[DomoLineage_Link]] = {}

        for pub_dep in subscription_link.dependencies:
            if pub_dep.type != "PUBLICATION":
                continue

            for entity_link in pub_dep.dependencies:
                if entity_link.type == "PAGE":
                    result.setdefault("PAGE", []).append(entity_link)
                    # Cards live on the publisher page
                    for page_child in entity_link.dependencies:
                        if page_child.type == "CARD":
                            result.setdefault("CARD", []).append(page_child)

                elif entity_link.type == "DATA_SOURCE":
                    result.setdefault("DATA_SOURCE", []).append(entity_link)

                elif entity_link.type == "CARD":
                    result.setdefault("CARD", []).append(entity_link)

        return result

    def _collect_subscriber_entities(
        self,
        subscription_link: DomoLineage_Link,
        link_by_id: dict[str, DomoLineage_Link],
    ) -> dict[str, list[DomoLineage_Link]]:
        """Collect subscriber entities that depend on a SUBSCRIPTION, grouped by type.

        For pages: scans all PAGE links to find those whose card dependencies
        are subscriber cards (since card.dependents may not be populated).
        """
        result: dict[str, list[DomoLineage_Link]] = {}

        for dependent in subscription_link.dependents:
            if dependent.type in ("CARD", "DATA_SOURCE"):
                result.setdefault(dependent.type, []).append(dependent)
            if dependent.type == "PAGE":
                result.setdefault("PAGE", []).append(dependent)

        # Find subscriber pages whose dependencies include subscriber cards
        sub_card_ids = {self._lineage_key(c) for c in result.get("CARD", [])}
        if sub_card_ids:
            for link in link_by_id.values():
                if link.type != "PAGE":
                    continue
                for dep in link.dependencies:
                    if self._lineage_key(dep) in sub_card_ids:
                        result.setdefault("PAGE", []).append(link)
                        break

        return result

    def _add_direct_link(
        self,
        subscriber_link: DomoLineage_Link,
        publisher_link: DomoLineage_Link,
    ) -> None:
        """Add a direct dependency between subscriber and publisher links."""
        existing_dep_keys = {self._lineage_key(d) for d in subscriber_link.dependencies}
        pub_key = self._lineage_key(publisher_link)
        if pub_key not in existing_dep_keys:
            subscriber_link.dependencies.append(publisher_link)

        existing_dnt_keys = {self._lineage_key(d) for d in publisher_link.dependents}
        sub_key = self._lineage_key(subscriber_link)
        if sub_key not in existing_dnt_keys:
            publisher_link.dependents.append(subscriber_link)

    @staticmethod
    def _trace_subscription_chain(
        link: DomoLineage_Link, target_type: str = "DATA_SOURCE"
    ) -> str | None:
        """Walk entity → SUBSCRIPTION → PUBLICATION → target_type.

        Returns the publisher entity id of the given type if the chain resolves.
        """
        for sub_dep in link.dependencies:
            if sub_dep.type != "SUBSCRIPTION":
                continue
            for pub_dep in sub_dep.dependencies:
                if pub_dep.type != "PUBLICATION":
                    continue
                for entity_dep in pub_dep.dependencies:
                    if entity_dep.type == target_type:
                        return str(entity_dep.id)
        return None

    def _ensure_root_in_lineage(
        self,
        lineage: list[DomoLineage_Link],
        link_by_id: dict[str, DomoLineage_Link],
    ) -> DomoLineage_Link | None:
        """Create a lineage link for the root entity (self.parent) if not in lineage.

        The datacenter API returns upstream nodes but omits the root entity itself.
        For federation connection, we need the root (e.g., a subscriber page) present
        so it can be matched to its publisher counterpart.

        The root's dependencies are the CARD links at the top of the lineage
        (i.e., cards not referenced as a dependency by any other link).
        """
        if not self.parent:
            return None

        # IDs referenced as dependencies by other links
        dep_ids = set()
        for lk in lineage:
            for d in lk.dependencies:
                dep_ids.add(str(d.id))

        # Top-level links are those NOT referenced as a dependency
        top_links = [lk for lk in lineage if str(lk.id) not in dep_ids]

        link_cls = _get_lineage_link_class(self.parent_type)
        return link_cls(
            id=str(self.parent.id),
            auth=self.auth,
            entity=self.parent,
            _type=None,
            dependencies=top_links,
            dependents=[],
        )

    def _build_root_link(
        self,
        *,
        dependencies: list[DomoLineage_Link],
        dependents: list[DomoLineage_Link],
    ) -> DomoLineage_Link:
        if not self.parent:
            raise ValueError("Parent must be set to build root link")

        link_cls = _get_lineage_link_class(self.parent_type)
        return link_cls(
            id=str(self.parent.id),
            auth=self.auth,
            entity=self.parent,
            _type=None,
            dependencies=dependencies,
            dependents=dependents,
        )
