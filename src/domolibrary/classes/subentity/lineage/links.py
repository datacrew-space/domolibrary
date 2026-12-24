"""The lineage link class for each entity type.

A link resolves its entity through ``DomoEntity``'s dispatch registry, so this
module imports no entity class. ``domolibrary.classes.lineage_entities``, which
the package root imports, registers every class looked up here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from ....auth.base import DomoAuth
from ....base.entities import DomoEntity
from ....client.context import RouteContext
from .lineage_link import DomoLineage_Link, register_lineage_link

__all__ = [
    "DomoLineageLink_AppStudio",
    "DomoLineageLink_Card",
    "DomoLineageLink_Dataflow",
    "DomoLineageLink_Dataset",
    "DomoLineageLink_Page",
    "DomoLineageLink_Publication",
    "DomoLineageLink_Subscription",
]


@register_lineage_link("DATA_SOURCE")
@register_lineage_link("DATASET")
@dataclass
class DomoLineageLink_Dataset(DomoLineage_Link):
    async def get_entity(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context=None,
    ):
        """
        Get the entity associated with this lineage link.
        This method should be implemented by subclasses to return the appropriate entity.
        Uses DomoDataset factory to automatically detect views, federated datasets, etc.
        """
        if context is None:
            context = RouteContext(
                session=session,
                debug_api=debug_api,
            )

        return await DomoEntity._entity_dispatch_registry["DATA_SOURCE"].get_by_id(
            dataset_id=self.id,
            auth=self.auth,
            context=context,
            is_get_account=False,
        )


@register_lineage_link("DATAFLOW")
@dataclass
class DomoLineageLink_Dataflow(DomoLineage_Link):
    async def get_entity(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context=None,
    ):
        if context is None:
            context = RouteContext(
                session=session,
                debug_api=debug_api,
            )

        return await DomoEntity._entity_dispatch_registry["DATAFLOW"].get_by_id(
            dataflow_id=self.id,
            auth=self.auth,
            context=context,
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DomoLineageLink_Dataflow):
            return False
        return self.id == other.id and self.type == other.type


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
        if context is None:
            context = RouteContext(
                session=session,
                debug_api=debug_api,
            )

        return await DomoEntity._entity_dispatch_registry["CARD"].get_by_id(
            card_id=self.id,
            auth=self.auth,
            context=context,
        )


@register_lineage_link("PAGE")
@dataclass
class DomoLineageLink_Page(DomoLineage_Link):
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

        return await DomoEntity._entity_dispatch_registry["PAGE"].get_by_id(
            page_id=self.id,
            auth=self.auth,
            context=context,
        )


@register_lineage_link("DATA_APP")
@dataclass
class DomoLineageLink_AppStudio(DomoLineage_Link):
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

        return await DomoEntity._entity_dispatch_registry["DATA_APP"].get_by_id(
            appstudio_id=self.id,
            auth=self.auth,
            context=context,
        )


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
