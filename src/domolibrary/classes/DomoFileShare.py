from __future__ import annotations

__all__ = [
    "DomoFileShare",
    "DomoFileShares",
]

from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ..auth.base import DomoAuth
from ..base.entities import DomoEntity, DomoManager
from ..client.context import RouteContext
from ..client.response import ResponseGetData
from ..routes import fileshare as fileshare_routes


@dataclass
class DomoFileShare(DomoEntity):
    """Represents a single Domo FileShare entity."""

    entity_type: ClassVar[str] = "FILE_SHARE"
    has_lineage: ClassVar[bool] = False

    id: str
    auth: DomoAuth = field(repr=False)
    raw: dict = field(default_factory=dict, repr=False)

    name: str | None = None
    description: str | None = None

    @property
    def display_url(self) -> str:
        return (
            f"https://{self.auth.domo_instance}.domo.com/fileshare/v1/shares/{self.id}"
        )

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]) -> DomoFileShare:
        return cls(
            auth=auth,
            id=str(obj.get("id")),
            name=obj.get("name"),
            description=obj.get("description"),
            raw=obj,
        )

    @classmethod
    async def get_entity_by_id(
        cls,
        auth: DomoAuth,
        entity_id: str,
        debug_num_stacks_to_drop: int = 2,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        check_if_published: bool | None = None,
        parent_auth_retrieval_fn: Any | None = None,
        parent_auth: Any | None = None,
        **kwargs,
    ) -> DomoFileShare:
        """Internal wrapper used by base refresh() method."""
        return await cls.get_by_id(
            auth=auth,
            share_id=entity_id,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            debug_api=debug_api,
            session=session,
        )

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        share_id: str,
        debug_num_stacks_to_drop: int = 2,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoFileShare | ResponseGetData:
        """Retrieve a fileshare by filtering the full shares list."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        # No get-by-id endpoint exists; pull all shares and filter.
        res = await fileshare_routes.get_shares(
            auth=auth,
            context=context,
        )

        if return_raw:
            return res

        shares = res.response if isinstance(res.response, list) else []
        match = next((s for s in shares if str(s.get("id")) == str(share_id)), None)
        if match is None:
            return None
        return cls.from_dict(auth=auth, obj=match)

    async def get_permissions(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[dict] | ResponseGetData:
        """Return the permission list for this fileshare."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileshare_routes.get_share_permissions(
            share_id=self.id,
            auth=self.auth,
            context=context,
        )

        if return_raw:
            return res

        return res.response if isinstance(res.response, list) else res.response  # noqa: RUF034

    async def add_permissions(
        self,
        body: dict[str, Any],
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoFileShare | ResponseGetData:
        """Add permissions to this fileshare."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileshare_routes.add_share_permissions(
            share_id=self.id,
            auth=self.auth,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        await self.refresh()
        return self

    async def update(
        self,
        body: dict[str, Any],
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoFileShare | ResponseGetData:
        """Update this fileshare."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileshare_routes.update_share(
            share_id=self.id,
            auth=self.auth,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        await self.refresh()
        return self

    async def delete(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> bool | ResponseGetData:
        """Delete this fileshare."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileshare_routes.delete_share(
            share_id=self.id,
            auth=self.auth,
            context=context,
        )

        if return_raw:
            return res

        return res.is_success


@dataclass
class DomoFileShares(DomoManager):
    """Collection manager for DomoFileShare objects."""

    auth: DomoAuth = field(repr=False)

    async def get(
        self,
        *args: Any,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoFileShare] | ResponseGetData:
        """Return all fileshares as DomoFileShare instances."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileshare_routes.get_shares(
            auth=self.auth,
            context=context,
        )

        if return_raw:
            return res

        shares = res.response if isinstance(res.response, list) else []
        return [DomoFileShare.from_dict(auth=self.auth, obj=s) for s in shares]

    async def create(
        self,
        body: dict[str, Any],
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoFileShare | ResponseGetData:
        """Create a new fileshare and return a DomoFileShare instance."""
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await fileshare_routes.create_share(
            auth=self.auth,
            body=body,
            context=context,
        )

        if return_raw:
            return res

        return DomoFileShare.from_dict(auth=self.auth, obj=res.response)
