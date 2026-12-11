"""Lineage handler for Dataset entities."""

from __future__ import annotations

__all__ = ["DomoLineageLink_Dataset", "DomoLineage_Dataset"]

from dataclasses import dataclass
from typing import Any

import httpx

from ...client.context import RouteContext
from ...routes import datacenter as datacenter_routes
from ...utils import chunk_execution as dmce
from ..subentity.lineage.base import DomoLineage, register_lineage
from ..subentity.lineage.lineage_link import (
    DomoLineage_Link,
    _get_lineage_link_class,
    register_lineage_link,
)


@register_lineage(
    "DomoDataset",
    "DomoDataset_Default",
    "DomoDatasetView",
    "DomoSemanticModel",
)
@dataclass
class DomoLineage_Dataset(DomoLineage):
    """Lineage handler for dataset entities.

    The parent is the dataset entity this lineage is based off of (not a dependency).
    For dataset views, this fetches the parent dataset. For raw datasets, this
    fetches upstream dependencies (if any).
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
        """Get the dataset's immediate upstream dependencies.

        The parent is the dataset entity this lineage is based off of (not a dependency).
        For dataset views, this returns the parent dataset. For raw datasets,
        this returns upstream dependencies (typically empty).
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        # Always traverse upstream when called from get()
        res = await datacenter_routes.get_lineage_upstream(
            auth=self.parent.auth,
            entity_type=self.parent_type,
            entity_id=self.parent.id,
            max_depth=max_depth,
            traverse_up=True,  # Always upstream
            traverse_down=False,
            context=context,
        )

        if return_raw:
            return res

        async def _get_entity_from_dict(obj):
            link_cls = _get_lineage_link_class(obj["type"])
            # Create link instance first, then hydrate entity via instance method
            link = link_cls.from_dict(lineage_api_obj=obj, auth=self.auth)
            link.entity = await link.get_entity(context=context)
            return link

        dx_classes = await dmce.gather_with_concurrency(
            *[
                _get_entity_from_dict(obj)
                for _, obj in res.response.items()
                if str(obj["id"]) != str(self.parent.id)
            ],
            n=10,
        )

        # Return new list instead of mutating self.lineage
        return list(dx_classes)

    def get_parent_dataset(self) -> Any | None:
        """Get the parent dataset entity from lineage for dataset views.

        For dataset views, the parent dataset is included in the lineage as a DATA_SOURCE.
        This method extracts it from the lineage. For non-view datasets, returns None.

        Returns:
            The parent dataset entity instance, or None if not found or not a view

        Example:
            >>> lineage = await dataset_view.Lineage.get(max_depth=1)
            >>> parent = dataset_view.Lineage.get_parent_dataset()
            >>> if parent:
            ...     print(f"Parent dataset: {parent.name}")
        """
        # Only applicable for dataset views
        if not (hasattr(self.parent, "is_view") and self.parent.is_view):
            return None

        # The parent dataset should be the DATA_SOURCE in the lineage
        # (views typically have one parent dataset)
        for item in self.lineage:
            if item.type == "DATA_SOURCE" and hasattr(item, "entity") and item.entity:
                return item.entity

        return None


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
        from ...client.context import RouteContext
        from .core import DomoDataset

        if context is None:
            context = RouteContext(
                session=session,
                debug_api=debug_api,
            )

        return await DomoDataset.get_by_id(
            dataset_id=self.id,
            auth=self.auth,
            context=context,
        )
