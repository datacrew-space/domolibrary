from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from ..auth.base import DomoAuth
from ..client.context import RouteContext
from ..routes import page_gaps as page_gaps_routes


@dataclass
class DomoPageGaps:
    """Route shims for page endpoints not yet covered by the entity classes.

    Not a Manager: it has no get() and returns no entity collection.
    """

    auth: DomoAuth = field(repr=False)

    async def post_content_pages_adminsummary(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.post_content_pages_adminsummary(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_pages_bulk_move(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.put_content_pages_bulk_move(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_pages_bulk_owners_remove(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.post_pages_bulk_owners_remove(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_pages_pageorder(
        self,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.put_content_pages_pageorder(
            auth=self.auth,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_pages_pageid_cards_cardid(
        self,
        pageId: str,
        cardId: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.post_pages_pageid_cards_cardid(
            auth=self.auth,
            pageId=pageId,
            cardId=cardId,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_pages_pageid_duplicate(
        self,
        pageId: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.put_content_pages_pageid_duplicate(
            auth=self.auth,
            pageId=pageId,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_pages_pageid_duplicateasync(
        self,
        pageId: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.put_content_pages_pageid_duplicateasync(
            auth=self.auth,
            pageId=pageId,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_bulk_page_type_id(
        self,
        type: str,
        id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.delete_bulk_page_type_id(
            auth=self.auth,
            type=type,
            id=id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_pages_navigation(
        self,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.get_content_pages_navigation(
            auth=self.auth,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_content_pages_analyzer_filterviewid(
        self,
        filterViewId: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.delete_content_pages_analyzer_filterviewid(
            auth=self.auth,
            filterViewId=filterViewId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_content_pages_analyzer_filterviewid(
        self,
        filterViewId: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.get_content_pages_analyzer_filterviewid(
            auth=self.auth,
            filterViewId=filterViewId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def put_content_pages_pageid_analyzer(
        self,
        pageId: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.put_content_pages_pageid_analyzer(
            auth=self.auth,
            pageId=pageId,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_pages_pageid_analyzer_named(
        self,
        pageId: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.get_pages_pageid_analyzer_named(
            auth=self.auth,
            pageId=pageId,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def get_pages_page_id_collections(
        self,
        page_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.get_pages_page_id_collections(
            auth=self.auth,
            page_id=page_id,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def post_pages_page_id_collections(
        self,
        page_id: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.post_pages_page_id_collections(
            auth=self.auth,
            page_id=page_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response

    async def delete_pages_page_id_collections_page_collection_id(
        self,
        page_id: str,
        page_collection_id: str,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = (
            await page_gaps_routes.delete_pages_page_id_collections_page_collection_id(
                auth=self.auth,
                page_id=page_id,
                page_collection_id=page_collection_id,
                context=context,
            )
        )
        if return_raw:
            return res
        return res.response

    async def put_pages_page_id_collections_page_collection_id(
        self,
        page_id: str,
        page_collection_id: str,
        body: dict[str, Any] | list[Any] | None = None,
        return_raw: bool = False,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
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
        res = await page_gaps_routes.put_pages_page_id_collections_page_collection_id(
            auth=self.auth,
            page_id=page_id,
            page_collection_id=page_collection_id,
            body=body,
            context=context,
        )
        if return_raw:
            return res
        return res.response
