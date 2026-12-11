"""Page management and collection operations."""

__all__ = ["DomoPages"]

from dataclasses import dataclass
from typing import Any

import httpx

from ...base.entities import DomoManager
from ...client.context import RouteContext
from ...routes.page import core as page_routes_core
from ...utils import chunk_execution as dmce


@dataclass
class DomoPages(DomoManager):
    """Manager for listing every page in an instance.

    Attributes:
        auth: Authenticated Domo session.
        pages: Cached list from the last ``get`` call, if any.
    """

    pages: list[Any] = None  # DomoPage

    async def get(self, **kwargs):
        """calls get_admin_summary to retrieve all pages in an instance"""
        return await self.get_admin_summary(**kwargs)

    async def get_admin_summary(
        self,
        search_title: str | None = None,
        parent_page_id: int | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """use admin_summary to retrieve all pages in an instance -- regardless of user access
        NOTE: some Page APIs will not return results if page access isn't explicitly shared
        """
        from .core import DomoPage

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        res = await page_routes_core.get_pages_adminsummary(
            auth=self.auth,
            context=context,
            search_title=search_title,
            page_parent_id=parent_page_id,
        )

        if return_raw:
            return res

        self.pages = await dmce.gather_with_concurrency(
            n=60,
            *[  # noqa: B026
                DomoPage._from_adminsummary(
                    page_obj, auth=self.auth, debug_api=debug_api, session=session
                )
                for page_obj in res.response
            ],
        )

        return self.pages
