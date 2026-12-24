"""Class-based approach for interacting with objective tags and tag categories."""

from __future__ import annotations

__all__ = ["DomoObjectiveTag", "DomoObjectiveTags"]

from dataclasses import dataclass, field
from typing import Any

import httpx

from ...base.entities import DomoSubEntity
from ...client.context import RouteContext
from ...routes.objectives import tags as objectives_routes_tags


@dataclass
class DomoObjectiveTag:
    """Represents a single objective tag."""

    id: int
    name: str = None
    category: dict[str, Any] = None
    raw: dict = field(repr=False, default=None)

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> DomoObjectiveTag:
        return cls(
            id=obj.get("id"),
            name=obj.get("name"),
            category=obj.get("category"),
            raw=obj,
        )


@dataclass
class DomoObjectiveTags(DomoSubEntity):
    """Sub-entity for managing an objective's assigned tags."""

    tags: list[DomoObjectiveTag] = field(default_factory=list)

    async def get(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoObjectiveTag]:
        """Populate tags from the parent objective's raw data."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        raw = getattr(self.parent, "raw", None) or {}
        self.tags = [DomoObjectiveTag.from_dict(obj) for obj in raw.get("tags", [])]
        return self.tags

    @staticmethod
    async def list_all(
        auth,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoObjectiveTag]:
        """List every tag available in the Goals product (not just this objective's)."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_tags.get_tags(auth=auth, context=context)
        return [DomoObjectiveTag.from_dict(obj) for obj in res.response]

    @staticmethod
    async def create(
        auth,
        name: str,
        category_id: int | None = None,
        category_name: str | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoObjectiveTag:
        """Create a new objective tag."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_tags.create_tag(
            auth=auth,
            name=name,
            category_id=category_id,
            category_name=category_name,
            context=context,
        )

        if return_raw:
            return res

        return DomoObjectiveTag.from_dict(res.response)

    @staticmethod
    async def update(
        auth,
        tag_id: int | str,
        payload: dict,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoObjectiveTag:
        """Update an existing objective tag."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await objectives_routes_tags.update_tag(
            auth=auth,
            tag_id=tag_id,
            payload=payload,
            context=context,
        )

        return DomoObjectiveTag.from_dict(res.response)

    @staticmethod
    async def delete(
        auth,
        tag_id: int | str,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Delete an objective tag."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await objectives_routes_tags.delete_tag(
            auth=auth,
            tag_id=tag_id,
            context=context,
        )
