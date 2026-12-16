"""Core DomoPage entity class and basic operations."""

__all__ = ["DomoPage", "DomoPage_Default", "DomoPages"]

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from ...auth.base import DomoAuth
from ...base import exceptions as dmex
from ...base.entities import DomoEntity_w_Lineage, DomoManager
from ...client.context import RouteContext
from ...client.trace_scope import within_trace
from ...routes.page import core as page_routes_core
from ...routes.page import crud as page_routes_crud
from ...utils import (
    DictDot as util_dd,
)
from ...utils import (
    chunk_execution as dmce,
)
from .. import DomoUser as dmu
from ..DomoGroup import core as dmg
from ..subentity.lineage.base import DomoLineage
from ..subentity.lineage.federation_context import FederationContext
from . import lineage
from .access_controller import DomoPageAccessController
from .layout import DomoPageLayout, PageLayout

# Imported only to register its classes, so no name is kept here.
del lineage


@dataclass
class DomoPage_Default(DomoEntity_w_Lineage):
    entity_type: ClassVar[str] = "PAGE"

    id: int
    auth: DomoAuth = field(repr=False)
    Lineage: DomoLineage | None = field(repr=False, default=None)

    title: str | None = None
    top_page_id: int | None = None
    parent_page_id: int | None = None
    is_locked: bool | None = None

    collections: list[dict] = field(default_factory=list)

    custom_attributes: dict[str, Any] = field(default_factory=dict)

    parent_page: dict[str, Any] | None = None  # DomoPage
    top_page: dict[str, Any] | None = None  # DomoPage
    children: list[Any] = field(default_factory=list)

    # Subentity composition (following DomoDataset pattern)
    Access: DomoPageAccessController | None = field(repr=False, default=None)
    Layout: DomoPageLayout | None = field(repr=False, default=None)

    # Include computed properties in serialization
    __serialize_properties__: ClassVar[tuple] = ("display_url",)

    def __post_init__(self):
        super().__post_init__()
        self.enable_federation_support()

        # Initialize subentities
        self.Access = DomoPageAccessController.from_parent(parent=self)
        self.Layout = DomoPageLayout.from_parent(parent=self)

    @property
    def matches_by_name(self) -> bool:
        """Once the cards are loaded, require a lock or a card on delivered data.

        Before that there is no evidence without further requests, so the
        title may match.
        """
        cards = getattr(self.Lineage, "cards", None)
        if cards is None or self.is_locked:
            return True
        return any(card.reads_published_data for card in cards)

    @property
    def has_publish_evidence(self) -> bool:
        # Observed, unverified elsewhere: the one page delivered by publish was
        # locked. A local page can be locked too.
        return bool(self.is_locked)

    @property
    def name(self) -> str:
        """Get the display name for this page.

        Implements abstract property from DomoEntity_w_Lineage.
        Pages use the 'title' field as their display name.

        Returns:
            Page title, or "Untitled Page {id}" as fallback
        """
        return self.title or f"Untitled Page {self.id}"

    @property
    def entity_name(self) -> str:
        """Get the display name for this page.

        Pages use the 'title' field as their display name.

        Returns:
            Page title, or page ID as fallback
        """
        return str(self.title) if self.title else str(self.id)

    @property
    def display_url(self):
        return f"https://{self.auth.domo_instance}.domo.com/page/{self.id}"

    def to_dict(
        self, override_fn: Callable | None = None, return_snake_case: bool = False
    ) -> dict:
        """Serialize page for export/debugging with layout card details."""
        if override_fn:
            return override_fn(self)

        result = super().to_dict(return_snake_case=return_snake_case)

        layout_key = "layout" if return_snake_case else "Layout"
        cards_key = "cards" if return_snake_case else "Cards"

        def _serialize_card(card: Any) -> Any:
            return self._serialize_related_entity(
                card,
                return_snake_case=return_snake_case,
                include_entity_type=True,
            )

        if self.Layout and self.Layout.cards:
            layout_payload: dict[str, Any] = {
                cards_key: [
                    c
                    for c in (_serialize_card(c) for c in self.Layout.cards)
                    if c is not None
                ]
            }
            result[layout_key] = layout_payload

        return result

    async def _get_domo_owners_from_dd(
        self,
        owners: util_dd.DictDot,
        suppress_no_results_error: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        debug_num_stacks_to_drop: int = 3,
    ):
        if not owners or len(owners) == 0:
            return []

        domo_groups = []
        domo_users = []

        owner_group_ls = [
            owner.id for owner in owners if owner.type == "GROUP" and owner.id
        ]

        if len(owner_group_ls) > 0:
            domo_groups = await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    dmg.DomoGroup.get_by_id(
                        group_id=group_id,
                        auth=self.auth,
                        debug_api=debug_api,
                        session=session,
                        debug_num_stacks_to_drop=debug_num_stacks_to_drop,
                    )
                    for group_id in owner_group_ls
                ],
            )

        owner_user_ls = [
            owner.id for owner in owners if owner.type == "USER" and owner.id
        ]

        if len(owner_user_ls) > 0:
            domo_users_manager = dmu.DomoUsers(auth=self.auth)
            domo_users = await domo_users_manager.search_by_id(
                user_ids=owner_user_ls,
                only_allow_one=False,
                suppress_no_results_error=suppress_no_results_error,
            )

        owner_ce = (domo_groups or []) + (domo_users or [])

        res = []
        for owner in owner_ce:
            if isinstance(owner, list):
                [res.append(member) for member in owner]
            else:
                res.append(owner)

        return res

    @classmethod
    def _from_content_stacks_v3(
        cls,
        page_obj,
        auth: DomoAuth = None,
        owners: list[Any] | None = None,
    ):
        dd = page_obj
        if isinstance(page_obj, dict):
            dd = util_dd.DictDot(page_obj)

        pg = cls(
            id=int(dd.id),
            title=dd.title,
            raw=page_obj,
            parent_page_id=int(dd.page.parentPageId) if dd.page.parentPageId else None,
            collections=dd.collections,
            is_locked=getattr(dd, "locked", None),
            auth=auth,
        )

        if hasattr(dd, "pageLayoutV4") and dd.pageLayoutV4 is not None:
            pg.Layout.layout = PageLayout.from_dict(dd=dd.pageLayoutV4)

        return pg

    @classmethod
    async def get_by_id(
        cls,
        page_id: str,
        auth: DomoAuth,
        suppress_no_results_error: bool = True,
        return_raw: bool = False,
        debug_api: bool = False,
        include_layout: bool = False,
        # if True, will drill down to all the Children.  Set to False to prevent calculating children
        debug_num_stacks_to_drop=2,
        session: httpx.AsyncClient = None,
        id=None,
        *,
        context: RouteContext | None = None,
    ):
        page_id = page_id or id

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=cls.__name__,
        )

        res = await page_routes_core.get_page_by_id(
            auth=auth,
            page_id=page_id,
            include_layout=include_layout,
            context=context,
        )

        if return_raw:
            return res

        # Fetch owners if present in response
        owners = None
        dd = (
            util_dd.DictDot(res.response)
            if isinstance(res.response, dict)
            else res.response
        )
        if hasattr(dd, "page") and dd.page.owners and len(dd.page.owners) > 0:
            pg_temp = cls(
                id=int(dd.id),
                title=dd.title,
                raw=res.response,
                parent_page_id=(
                    int(dd.page.parentPageId) if dd.page.parentPageId else None
                ),
                collections=dd.collections,
                auth=auth,
            )
            owners = await pg_temp._get_domo_owners_from_dd(
                dd.page.owners,
                suppress_no_results_error=suppress_no_results_error,
                debug_api=debug_api,
                session=session,
                debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            )

        pg = cls._from_content_stacks_v3(
            page_obj=res.response,
            auth=auth,
            owners=owners,
        )

        pg.custom_attributes["parent_page"] = None
        pg.custom_attributes["top_page"] = None

        return pg

    @classmethod
    async def get_entity_by_id(cls, entity_id: str, **kwargs):
        return await cls.get_by_id(page_id=entity_id, **kwargs)

    @classmethod
    def from_dict(cls, **kwargs):
        return cls._from_content_stacks_v3(**kwargs)

    @classmethod
    async def _from_adminsummary(
        cls,
        page_obj,
        auth: DomoAuth,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
    ):

        dd = page_obj

        if isinstance(page_obj, dict):
            dd = util_dd.DictDot(page_obj)

        page_id = int(dd.id or dd.pageId)

        parent_page_id = int(dd.parentPageId) if dd.parentPageId else page_id

        top_page_id = int(dd.topPageId) if dd.topPageId else parent_page_id

        pg = cls(
            id=page_id,
            title=dd.title or dd.pageTitle,
            raw=page_obj,
            parent_page_id=parent_page_id,
            top_page_id=top_page_id,
            collections=dd.collections,
            is_locked=dd.locked,
            auth=auth,
        )

        if dd.page and dd.page.owners and len(dd.page.owners) > 0:
            pg.owners = await pg._get_domo_owners_from_dd(
                dd.page.owners, debug_api=debug_api, session=session
            )

        # Local import: DomoCard.card_default -> manager_page imports DomoPage.core, so a
        # module-level import here closes a DomoCard <-> DomoPage cycle.
        from ..DomoCard import core as dmc_core

        if dd.cards and len(dd.cards) > 0:
            pg.cards = await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    dmc_core.DomoCard.get_by_id(
                        card_id=card.id, auth=auth, session=session, debug_api=debug_api
                    )
                    for card in dd.cards
                ],
            )

        return pg

    @classmethod
    async def _from_bootstrap(
        cls,
        page_obj,
        auth: DomoAuth = None,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
    ):
        dd = page_obj
        if isinstance(page_obj, dict):
            dd = util_dd.DictDot(page_obj)

        pg = cls(
            id=int(dd.id),
            title=dd.title,
            raw=page_obj,
            auth=auth,
        )

        if isinstance(dd.owners, list) and len(dd.owners) > 0:
            pg.owners = await pg._get_domo_owners_from_dd(
                dd.owners, debug_api=debug_api, session=session
            )

        if isinstance(dd.children, list) and len(dd.children) > 0:
            pg.children = await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    cls._from_bootstrap(
                        page_obj=child_dd,
                        auth=auth,
                        debug_api=debug_api,
                        session=session,
                    )
                    for child_dd in dd.children
                    if child_dd.type == "page"
                ],
            )

        return pg

    async def get_parents(self):
        if not self.parent_page_id:
            return self.custom_attributes

        if not self.top_page_id:
            page_as = next(
                pg
                for pg in (await DomoPages(auth=self.auth).get(search_title=self.id))
                if pg.id == self.id
            )
            self.top_page_id = page_as.top_page_id
            self.top_page = page_as

        if self.id == self.top_page_id:
            self.custom_attributes["top_page"] = self.top_page

        parent_page_as = next(
            pg
            for pg in (
                await DomoPages(auth=self.auth).get(search_title=self.parent_page_id)
            )
            if pg.id == self.parent_page_id
        )

        if self.parent_page_id == parent_page_as.id:
            self.parent_page = parent_page_as

        self.custom_attributes["parent_page"] = parent_page_as

        if not self.custom_attributes.get("path"):
            self.custom_attributes["path"] = []

        self.custom_attributes["path"].append(parent_page_as)

        if self.id != self.top_page_id:
            await self.get_parents(page=parent_page_as)

        return self.custom_attributes

    async def get_children(self, is_suppress_errors: bool = False):
        async def _get_children_recur(parent_page, is_suppress_errors: bool = False):
            parent_page.children = parent_page.children or []

            try:
                child_pages = await DomoPages(auth=parent_page.auth).get(
                    parent_page_id=parent_page.id,
                )

                parent_page.children = [
                    child
                    for child in child_pages
                    if child is not None and child.parent_page_id == parent_page.id
                ]

                await dmce.gather_with_concurrency(
                    n=10,
                    *[  # noqa: B026
                        _get_children_recur(
                            parent_page=cp,
                            is_suppress_errors=is_suppress_errors,
                        )
                        for cp in parent_page.children
                    ],
                )

                return self.children

            except dmex.DomoError:
                if not is_suppress_errors:
                    raise

        self.children = await _get_children_recur(
            parent_page=self,
            is_suppress_errors=is_suppress_errors,
        )

        return self.children

    def flatten_children(self, path=None, hierarchy=0, results=None):
        results = results or []

        path = f"{path} > {self.title}" if path else self.title

        results.append({"hierarchy": hierarchy, "path": path, "page": self})

        if self.children:
            [
                child.flatten_children(path, hierarchy + 1, results)
                for child in self.children
            ]

        return results


class DomoPage(DomoPage_Default, force_register=True):
    """DomoPage entity with federation support via FederationContext."""

    @classmethod
    @within_trace
    async def get_by_id(
        cls,
        page_id: str,
        auth: DomoAuth,
        suppress_no_results_error: bool = True,
        return_raw: bool = False,
        debug_api: bool = False,
        include_layout: bool = False,
        debug_num_stacks_to_drop=2,
        session: httpx.AsyncClient = None,
        id=None,
        check_if_published: bool | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        max_subscriptions_to_check: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Retrieve page data as a DomoPage instance.

        Args:
            page_id: Page identifier
            auth: Authentication object
            suppress_no_results_error: Suppress errors when no results found
            return_raw: Return raw API response
            debug_api: Enable debug logging
            include_layout: Include page layout in response
            debug_num_stacks_to_drop: Stack frames to drop in debug output
            session: Optional HTTP session
            id: Alternative parameter for page_id
            check_if_published: When True, checks if page is published (requires subscription check).
                If None and either parent_auth or parent_auth_retrieval_fn is provided, defaults to True.
            parent_auth_retrieval_fn: Callable returning publisher auth when given publisher domain
            parent_auth: Pre-existing publisher auth (alternative to parent_auth_retrieval_fn)
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            DomoPage instance
        """
        # Auto-enable publish checking when parent auth is provided (either directly or via retrieval fn)
        # unless explicitly disabled
        if (parent_auth_retrieval_fn or parent_auth) and check_if_published is None:
            check_if_published = True

        page_id = page_id or id

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            parent_class=cls.__name__,
            **context_kwargs,
        )

        # Get page data
        res = await page_routes_core.get_page_by_id(
            auth=auth,
            page_id=page_id,
            include_layout=include_layout,
            context=context,
        )

        if return_raw:
            return res

        is_published = False
        subscription = None

        if check_if_published and (parent_auth_retrieval_fn or parent_auth):
            # Create a retrieval function from parent_auth if only parent_auth was provided
            def parent_auth_for(_domain, **_kwargs):
                return parent_auth

            effective_retrieval_fn = parent_auth_retrieval_fn
            if not effective_retrieval_fn and parent_auth:
                effective_retrieval_fn = parent_auth_for

            probe = FederationContext.from_entity_id(
                auth=auth,
                entity_id=str(page_id),
                entity_type="PAGE",
            )
            is_published = await probe.check_if_published(
                retrieve_parent_auth_fn=effective_retrieval_fn,
                entity_type="PAGE",
                session=session,
                debug_api=debug_api,
                max_subscriptions_to_check=max_subscriptions_to_check,
            )
            if is_published:
                subscription = probe.subscription

        # Fetch owners if present in response
        owners = None
        dd = (
            util_dd.DictDot(res.response)
            if isinstance(res.response, dict)
            else res.response
        )
        if hasattr(dd, "page") and dd.page.owners and len(dd.page.owners) > 0:
            pg_temp = DomoPage_Default(
                id=int(dd.id),
                title=dd.title,
                raw=res.response,
                parent_page_id=(
                    int(dd.page.parentPageId) if dd.page.parentPageId else None
                ),
                collections=dd.collections,
                auth=auth,
            )
            owners = await pg_temp._get_domo_owners_from_dd(
                dd.page.owners,
                suppress_no_results_error=suppress_no_results_error,
                debug_api=debug_api,
                session=session,
                debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            )

        # Create page instance
        pg = cls._from_content_stacks_v3(
            page_obj=res.response,
            auth=auth,
            owners=owners,
        )

        if is_published and subscription:
            helper = pg.enable_federation_support()
            helper.hydrate_from_existing(
                subscription=subscription,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                content_type="PAGE",
                entity_id=str(page_id),
            )

        # Auto-trace lineage if parent_auth_retrieval_fn is provided
        if parent_auth_retrieval_fn and pg.Lineage:
            await pg.Lineage.get(
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                session=session,
                debug_api=debug_api,
                context=context,
            )

        pg.custom_attributes["parent_page"] = None
        pg.custom_attributes["top_page"] = None

        return pg

    @classmethod
    async def create(
        cls,
        auth: DomoAuth,
        title: str,
        parent_page_id: int = 0,
        *,
        return_raw: bool = False,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Create a new page (dashboard) and return the hydrated DomoPage.

        For a full dashboard (page + cards + layout) use
        ``dashboard_builder.create_dashboard``; this creates the page shell.

        Args:
            auth: DomoAuth instance.
            title: Page title.
            parent_page_id: Parent page id (0 for a top-level page).
            return_raw: Return the raw create response instead of a DomoPage.
            context: Optional RouteContext.
        """
        # create + hydrate reuse one pooled session via auth-level connection
        # reuse (RouteContext.reuse_session, default on).
        res = await page_routes_crud.create_page(
            auth=auth,
            title=title,
            parent_page_id=parent_page_id,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        page_id = res.response.get("pageId") if isinstance(res.response, dict) else None
        if not page_id:
            raise ValueError(
                f"create_page response did not contain a pageId: {res.response!r}"
            )

        return await cls.get_by_id(page_id=str(page_id), auth=auth, context=context)

    async def delete(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Delete this page."""
        context = RouteContext.build_context(context=context, **context_kwargs)
        return await page_routes_crud.delete_page(
            auth=self.auth, page_id=str(self.id), context=context
        )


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
