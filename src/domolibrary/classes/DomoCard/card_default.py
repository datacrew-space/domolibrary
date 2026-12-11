"""Default DomoCard implementation"""

from __future__ import annotations

__all__ = [
    "Card_DownloadSourceCodeError",
    "DomoCardAccessController",
    "DomoCard_BeastModesManager",
    "DomoCard_DatasetsManager",
    "DomoCard_Default",
    "DomoCard_OwnerManager",
    "DomoCard_PageManager",
]

import asyncio
import json
import os
from collections.abc import Callable
from copy import deepcopy
from dataclasses import InitVar, dataclass, field
from typing import Any, ClassVar

import httpx

from ...auth import DomoAuth
from ...base.entities import DomoEntity_w_Lineage
from ...base.exceptions import ClassError, DomoError
from ...client.context import RouteContext
from ...routes import card as card_routes
from ...utils import files as dmfi
from ...utils.logging import (
    DomoEntityObjectProcessor,
    LogDecoratorConfig,
    log_call,
)
from ..DomoAppDb import AppDbCollections
from ..DomoGroup.core import DomoGroup
from ..DomoUser import DomoUser
from ..subentity.lineage import DomoLineage
from .access_controller import DomoCardAccessController
from .manager_beastmodes import DomoCard_BeastModesManager
from .manager_dataset import DomoCard_DatasetsManager
from .manager_definition import DomoCard_DefinitionManager
from .manager_owner import DomoCard_OwnerManager
from .manager_page import DomoCard_PageManager


@dataclass
class DomoCard_Default(DomoEntity_w_Lineage):
    """Base DomoCard implementation with core functionality"""

    entity_type: ClassVar[str] = "CARD"

    id: str
    auth: DomoAuth = field(repr=False)
    Lineage: DomoLineage | None = field(repr=False, default=None)
    Definition: DomoCard_DefinitionManager | None = field(repr=False, default=None)
    Datasets: DomoCard_DatasetsManager | None = field(repr=False, default=None)
    Owners: DomoCard_OwnerManager | None = field(repr=False, default=None)
    Pages: DomoCard_PageManager | None = field(repr=False, default=None)
    Access: DomoCardAccessController | None = field(repr=False, default=None)
    BeastModes: DomoCard_BeastModesManager | None = field(repr=False, default=None)

    title: str | None = None
    description: str | None = None
    type: str | None = None
    urn: str | None = None
    chart_type: str | None = None
    badge_type: str | None = None
    dataset_id: str | None = None

    datastore_id: str | None = None

    domo_collections: list[Any] = field(default_factory=list)
    domo_source_code: Any = None

    certification: dict | None = None
    _init_owners: InitVar[list[Any] | None] = None
    pages: list[Any] = field(default_factory=list, repr=False)

    @property
    def datasets(self) -> list[Any]:  # DomoDataset
        """Legacy property access - prefer using Datasets.get() for async operations"""
        # This property can't be async, so it returns empty list if not already fetched
        # Users should call await card.Datasets.get() to populate datasets
        return []

    @property
    def name(self) -> str:
        """Get the display name for this card.

        Implements abstract property from DomoEntity_w_Lineage.
        Cards use the 'title' field as their display name.

        Returns:
            Card title, or "Untitled Card {id}" as fallback
        """
        return self.title or f"Untitled Card {self.id}"

    @property
    def entity_name(self) -> str:
        """Get the display name for this card.

        Cards use the 'title' field as their display name.

        Returns:
            Card title, or card ID as fallback
        """
        return str(self.title) if self.title else self.id

    def __post_init__(self, _init_owners: list[Any] | None = None):  # noqa: RUF033
        super().__post_init__()
        self.enable_federation_support()
        self.Definition = DomoCard_DefinitionManager(parent=self)
        self.Datasets = DomoCard_DatasetsManager(auth=self.auth, parent=self)
        self.Owners = DomoCard_OwnerManager.from_parent(auth=self.auth, parent=self)
        self.Pages = DomoCard_PageManager.from_parent(auth=self.auth, parent=self)
        self.Access = DomoCardAccessController.from_parent(parent=self)
        self.BeastModes = DomoCard_BeastModesManager.from_parent(parent=self)
        if _init_owners is not None:
            self.Owners.owners = list(_init_owners)

    @property
    def is_federated(self) -> bool:
        """Check if this card is federated"""
        return self._is_federated(self.raw)

    @property
    def owners(self) -> list[Any]:
        """Return owners from the Owners manager when available."""
        if self.Owners and self.Owners.owners is not None:
            return self.Owners.owners
        return []

    @property
    def display_url(self) -> str:
        return f"https://{self.auth.domo_instance}.domo.com/kpis/details/{self.id}"

    def to_dict(
        self, override_fn: Callable | None = None, return_snake_case: bool = False
    ) -> dict:
        """Serialize card for export/debugging with safe owner serialization."""
        if override_fn:
            return override_fn(self)

        result = super().to_dict(return_snake_case=return_snake_case)

        owners_key = "owners" if return_snake_case else "Owners"
        pages_key = "pages" if return_snake_case else "Pages"

        def _serialize_owner(owner: Any) -> Any:
            if owner is None:
                return None
            if isinstance(owner, dict):
                return owner

            owner_id = getattr(owner, "id", None)
            owner_type = getattr(owner, "entity_type", None) or owner.__class__.__name__
            display_name = getattr(owner, "display_name", None) or getattr(
                owner, "name", None
            )

            if return_snake_case:
                owner_dict = {"id": owner_id, "entity_type": owner_type}
                if display_name:
                    owner_dict["display_name"] = display_name
            else:
                owner_dict = {"id": owner_id, "entityType": owner_type}
                if display_name:
                    owner_dict["displayName"] = display_name

            return owner_dict

        if self.owners:
            result[owners_key] = [
                o for o in (_serialize_owner(o) for o in self.owners) if o is not None
            ]

        def _serialize_page(page: Any) -> Any:
            return self._serialize_related_entity(
                page,
                return_snake_case=return_snake_case,
                include_entity_type=False,
            )

        if self.pages:
            result[pages_key] = [
                p for p in (_serialize_page(p) for p in self.pages) if p is not None
            ]

        return result

    @staticmethod
    def _is_federated(obj: dict[str, Any]) -> bool:
        """
        Returns True if the card metadata indicates federation.

        Checks for an explicit 'isFederated' flag, then scans all datasources for federation indicators
        in 'displayType', 'dataType', or 'providerType'.

        See docs/domo_concepts/federated_and_published_entities.md for details.
        """
        # First check explicit flag
        if obj.get("isFederated") is True:
            return True

        # Then check datasources for federation indicators
        datasources = obj.get("datasources", [])
        if not datasources:
            return False

        for ds in datasources:
            display_type = (ds.get("displayType") or "").upper()
            data_type = (ds.get("dataType") or "").upper()
            provider_type = (ds.get("providerType") or "").upper()

            has_federate = any(
                [
                    "FEDERAT" in display_type,
                    "FEDERAT" in data_type,
                    "FEDERAT" in provider_type,
                ]
            )

            if has_federate:
                return True

        return False

    @classmethod
    def from_dict(
        cls,
        auth: DomoAuth,
        obj: dict[str, Any],
        owners: list[Any] | None = None,
        pages: list[Any] | None = None,
    ):
        """Synchronous factory method for dict → Card construction.

        Build a DomoCard_Default instance from a metadata dictionary and owners list.

        This method does not invoke any other class methods or perform additional API calls.
        All required data must be provided in the arguments.

        Args:
            auth: DomoAuth instance for authentication
            obj: Card metadata dictionary (from API)
            owners: List of owner entities (DomoUser/DomoGroup), optional

        Returns:
            DomoCard_Default instance
        """
        owners = owners or []
        pages = pages or []

        card = cls(
            auth=auth,
            id=obj.get("id"),
            raw=obj,
            title=obj.get("title"),
            description=obj.get("description"),
            type=obj.get("type"),
            urn=obj.get("urn"),
            certification=obj.get("certification"),
            chart_type=obj.get("metadata", {}).get("chartType"),
            badge_type=obj.get("metadata", {}).get("chartType"),  # same as chartType
            dataset_id=(
                obj.get("datasources", [])[0].get("dataSourceId")
                if obj.get("datasources")
                else None
            ),
            _init_owners=owners,
            pages=pages,
            datastore_id=obj.get("domoapp", {}).get("id"),
        )

        return card  # noqa: RET504

    @classmethod
    async def hydrate_card_metadata(
        cls,
        cards: list[DomoCard_Default],
        auth: DomoAuth,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> None:
        """Batch-hydrate card metadata (chartType/badge_type) from the API.

        The lineage API does not include card metadata. This method fetches
        metadata for all cards in a single batch request and updates their
        badge_type and chart_type fields in-place.

        Args:
            cards: List of DomoCard instances to hydrate
            auth: Authentication object
            context: Optional RouteContext
            **context_kwargs: Additional context parameters
        """
        if not cards:
            return

        context = RouteContext.build_context(context=context, **context_kwargs)

        # Filter to cards that don't already have badge_type
        cards_needing_hydration = [c for c in cards if not c.badge_type]
        if not cards_needing_hydration:
            return

        card_ids = [str(c.id) for c in cards_needing_hydration]

        res = await card_routes.get_cards_by_ids(
            card_ids=card_ids,
            auth=auth,
            context=context,
        )

        if not res.is_success:
            return

        # Build lookup by ID
        card_map = {str(c["id"]): c for c in res.response}

        for card in cards_needing_hydration:
            card_data = card_map.get(str(card.id))
            if not card_data:
                continue

            metadata = card_data.get("metadata", {})
            chart_type = metadata.get("chartType")
            if chart_type:
                card.badge_type = chart_type
                card.chart_type = chart_type

            # Also update raw if present
            if card.raw:
                card.raw.setdefault("metadata", {}).update(metadata)

    @classmethod
    async def _check_if_published(
        cls,
        auth: DomoAuth,
        card_id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
    ) -> bool:
        """Check if a card is part of a publish/subscribe relationship.

        Simplified approach: If the instance has subscriptions and the card is federated,
        it's likely published. Detailed content checking is expensive and error-prone.

        Args:
            auth: Authentication object
            card_id: Card ID to check
            session: Optional HTTP session
            debug_api: Enable debug logging

        Returns:
            True if card is likely published (instance has subscriptions), False otherwise
        """
        from ...classes.DomoEverywhere import DomoEverywhere

        try:
            # Get all subscriptions for this instance
            domo_everywhere = DomoEverywhere(auth=auth)
            await domo_everywhere.get_subscriptions()

            # If this instance has any subscriptions, federated cards are likely published
            # More detailed checking requires publication entity matching which is expensive
            return len(domo_everywhere.subscriptions) > 0

        except (DomoError, httpx.HTTPError, RuntimeError, ValueError):
            # If check fails completely, default to not published
            return False

    @classmethod
    @log_call(
        level_name="entity",
        config=LogDecoratorConfig(result_processor=DomoEntityObjectProcessor()),
    )
    async def get_by_id(  # noqa: C901
        cls,
        auth: DomoAuth,
        card_id: str,
        optional_parts: str = "metadata,certification,datasources,drillPath,owners,properties,domoapp",
        check_if_published: bool | None = None,
        resolve_pages: bool | None = None,
        resolve_datasources: bool | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        max_subscriptions_to_check: int | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        is_suppress_errors: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """
        Retrieve a DomoCard by ID, including publication/certification status.

        Args:
            auth: DomoAuth instance
            card_id: Card ID to retrieve
            optional_parts: Comma-separated metadata parts to include (owners, certification, etc.)
            check_if_published: When True, checks if card is published (federated + subscriptions).
                If None and either parent_auth or parent_auth_retrieval_fn is provided, defaults to True.
            resolve_pages: When True, resolve page entities from metadata and link in lineage.
                If None, preserves current behavior (resolve pages if present).
            resolve_datasources: When True, resolve dataset entities from datasources and link in lineage.
                If None, defaults to False (no dataset resolution).
            parent_auth_retrieval_fn: Callable returning publisher auth when given publisher domain
            parent_auth: Pre-existing publisher auth (alternative to parent_auth_retrieval_fn)
            max_subscriptions_to_check: Optional limit when scanning subscriptions
            debug_api: Enable API debug logging
            session: Optional httpx session
            return_raw: If True, return raw API response
            is_suppress_errors: If True, suppress errors during owner resolution (handled via Access)
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            DomoCard_Default instance (or raw response if return_raw)

        Processing steps:
            1. Fetch card metadata from API (includes owners, certification, datasources, etc.)
            2. If return_raw, return API response directly
            3. If card is federated and check_if_published is True, run additional check for publication status
            4. Build DomoCard_Default instance
        """
        # Auto-enable publish checking when parent auth is provided (either directly or via retrieval fn)
        # unless explicitly disabled
        if (parent_auth_retrieval_fn or parent_auth) and check_if_published is None:
            check_if_published = True

        context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=1,
            **context_kwargs,
        )

        resolve_pages = True if resolve_pages is None else resolve_pages
        resolve_datasources = (
            False if resolve_datasources is None else resolve_datasources
        )

        res = await card_routes.get_card_metadata(
            auth=auth,
            card_id=card_id,
            optional_parts=optional_parts,
            context=context,
        )

        if return_raw:
            return res

        pages: list[Any] = []

        # Check if published (if federated and check enabled)
        is_published = False
        subscription = None
        if (
            check_if_published
            and cls._is_federated(res.response)
            and (parent_auth_retrieval_fn or parent_auth)
        ):
            # Create a retrieval function from parent_auth if only parent_auth was provided
            def parent_auth_for(_domain, **_kwargs):
                return parent_auth

            effective_retrieval_fn = parent_auth_retrieval_fn
            if not effective_retrieval_fn and parent_auth:
                effective_retrieval_fn = parent_auth_for

            # Local import to avoid circular dependency
            from ..subentity.lineage.federation_context import FederationContext

            probe = FederationContext.from_entity_id(
                auth=auth,
                entity_id=str(card_id),
                entity_type="CARD",
            )
            is_published = await probe.check_if_published(
                retrieve_parent_auth_fn=effective_retrieval_fn,
                entity_type="CARD",
                session=session,
                debug_api=debug_api,
                max_subscriptions_to_check=max_subscriptions_to_check,
                context=context,
            )
            if is_published:
                subscription = probe.subscription

        domo_card = cls.from_dict(
            auth=auth,
            obj=res.response,
            owners=[],
            pages=pages,
        )

        if resolve_pages and domo_card.Pages:
            pages = await domo_card.Pages.get(context=context)
            domo_card.pages = pages

        datasets: list[Any] = []
        if resolve_datasources and domo_card.Datasets:
            datasets = await domo_card.Datasets.get(
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                context=context,
            )

        if domo_card.Lineage and (resolve_pages or resolve_datasources):
            from ..DomoDataset.lineage import DomoLineageLink_Dataset
            from ..DomoPage.lineage import DomoLineageLink_Page
            from .lineage import DomoLineageLink_Card

            card_link = DomoLineageLink_Card(
                auth=domo_card.auth,
                id=str(domo_card.id),
                entity=domo_card,
                _type=None,
                dependents=[],
                dependencies=[],
            )

            dataset_links: list[Any] = []
            for dataset in datasets:
                dataset_link = DomoLineageLink_Dataset(
                    auth=dataset.auth,
                    id=str(dataset.id),
                    entity=dataset,
                    _type=None,
                    dependencies=[],
                    dependents=[card_link],
                )
                dataset_links.append(dataset_link)
                card_link.dependencies.append(dataset_link)

            page_links: list[Any] = []
            for page in pages:
                page_link = DomoLineageLink_Page(
                    auth=page.auth,
                    id=str(page.id),
                    entity=page,
                    _type=None,
                    dependencies=[card_link],
                    dependents=[],
                )
                page_links.append(page_link)
                card_link.dependents.append(page_link)

            domo_card.Lineage.lineage = [card_link, *dataset_links, *page_links]
            domo_card.Lineage.immediate_dependencies = list(card_link.dependencies)
            domo_card.Lineage.immediate_dependents = list(card_link.dependents)

        if is_published and subscription:
            helper = domo_card.enable_federation_support()
            helper.hydrate_from_existing(
                subscription=subscription,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                content_type="CARD",
                entity_id=str(card_id),
            )

        # Auto-trace lineage if parent_auth_retrieval_fn is provided
        if parent_auth_retrieval_fn and domo_card.Lineage:
            await domo_card.Lineage.get(
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                session=session,
                debug_api=debug_api,
                context=context,
            )

        return domo_card

    @classmethod
    async def get_entity_by_id(
        cls,
        auth: DomoAuth,
        entity_id: str,
        is_suppress_errors: bool = False,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            debug_num_stacks_to_drop=1,
            **context_kwargs,
        )

        return await cls.get_by_id(
            auth=auth,
            card_id=entity_id,
            is_suppress_errors=is_suppress_errors,
            context=context,
        )

    async def get_pages(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """Refresh pages this card appears on."""
        if not self.Pages:
            self.Pages = DomoCard_PageManager.from_parent(auth=self.auth, parent=self)

        return await self.Pages.get(
            debug_api=debug_api,
            session=session,
            context=context,
            **context_kwargs,
        )

    async def get_owners(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """Refresh owners for this card."""
        if not self.Owners:
            self.Owners = DomoCard_OwnerManager.from_parent(auth=self.auth, parent=self)

        return await self.Owners.get(
            debug_api=debug_api,
            session=session,
            context=context,
            **context_kwargs,
        )

    async def add_owners(
        self,
        owners: list[Any],
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """Add owners (users or groups) to this card."""
        if not self.Owners:
            self.Owners = DomoCard_OwnerManager.from_parent(auth=self.auth, parent=self)

        return await self.Owners.add_owners(
            owners=owners,
            debug_api=debug_api,
            session=session,
            context=context,
            **context_kwargs,
        )

    async def remove_owners(
        self,
        owners: list[Any],
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """Remove owners (users or groups) from this card."""
        if not self.Owners:
            self.Owners = DomoCard_OwnerManager.from_parent(auth=self.auth, parent=self)

        return await self.Owners.remove_owners(
            owners=owners,
            debug_api=debug_api,
            session=session,
            context=context,
            **context_kwargs,
        )

    async def share(
        self,
        auth: DomoAuth | None = None,
        domo_users: list[DomoUser] | None = None,
        domo_groups: list[DomoGroup] | None = None,
        message: str | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        from ...routes import datacenter as datacenter_routes

        context = RouteContext.build_context(
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=1,
            **context_kwargs,
        )

        if domo_groups:
            domo_groups = (
                domo_groups if isinstance(domo_groups, list) else [domo_groups]
            )
        if domo_users:
            domo_users = domo_users if isinstance(domo_users, list) else [domo_users]

        res = await datacenter_routes.share_resource(
            auth=auth or self.auth,
            resource_ids=[self.id],
            resource_type=datacenter_routes.ShareResource_Enum.CARD,
            group_ids=[group.id for group in domo_groups] if domo_groups else None,
            user_ids=[user.id for user in domo_users] if domo_users else None,
            message=message,
            context=context,
        )

        return res  # noqa: RET504

    async def get_collections(
        self,
        debug_api: bool = False,
        return_raw: bool = False,
        debug_num_stacks_to_drop: int = 2,
        *,
        context: RouteContext | None = None,
    ):
        context = RouteContext.build_context(
            context=context,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
        )

        domo_collections = await AppDbCollections(auth=self.auth).get_collections(
            datastore_id=self.datastore_id,
            context=context,
            return_raw=return_raw,
        )

        if return_raw:
            return domo_collections

        self.domo_collections = domo_collections

        return self.domo_collections

    async def get_source_code(
        self, debug_api: bool = False, try_auto_share: bool = False, **context_kwargs
    ):
        context = RouteContext.build_context(
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )
        await self.get_collections(context=context, debug_api=debug_api)

        collection_name = "ddx_app_client_code"
        code_collection = next(
            (
                domo_collection
                for domo_collection in self.domo_collections
                if domo_collection.name == collection_name
            ),
            None,
        )

        if not code_collection:
            raise Card_DownloadSourceCodeError(
                card=deepcopy(self),
                auth=self.auth,
                message=f"collection - {collection_name} not found for {self.title} - {self.id}",
            )

        documents = await code_collection.query_documents(
            debug_api=debug_api,
            try_auto_share=try_auto_share,
            context=context,
        )

        if not documents:
            raise Card_DownloadSourceCodeError(
                card=deepcopy(self),
                auth=self.auth,
                message=f"collection - {collection_name} - {code_collection.id} - unable to retrieve documents for {self.title} - {self.id}",
            )

        self.domo_source_code = documents[0]

        return self.domo_source_code

    async def download_source_code(
        self,
        download_folder="./EXPORT/",
        file_name=None,
        debug_api: bool = False,
        try_auto_share: bool = False,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            debug_api=debug_api,
            debug_num_stacks_to_drop=2,
            **context_kwargs,
        )
        doc = await self.get_source_code(
            debug_api=debug_api, try_auto_share=try_auto_share, context=context
        )

        if file_name:
            download_path = os.path.join(
                download_folder, dmfi.change_extension(file_name, new_extension=".json")
            )
            dmfi.upsert_folder(download_path)

            await asyncio.to_thread(_write_text, download_path, json.dumps(doc.content))
            return doc

        ddx_type = next(iter(doc.content))

        for key, value in doc.content[ddx_type].items():
            if key == "js":
                file_name = "app.js"
            elif key == "html":
                file_name = "index.html"
            elif key == "css":
                file_name = "styles.css"
            else:
                file_name = f"{key}.txt"

            download_path = os.path.join(
                download_folder, f"{ddx_type}/{self.id}/{file_name}"
            )
            dmfi.upsert_folder(download_path)

            await asyncio.to_thread(_write_text, download_path, value)

        return doc


def _write_text(path: str, text: str) -> None:
    with open(path, "w+", encoding="utf-8") as f:
        f.write(text)


@dataclass
class Card_DownloadSourceCodeError(ClassError):
    def __init__(self, card: DomoCard_Default, auth: DomoAuth, message: str):
        super().__init__(cls_instance=card, message=message, auth=auth)
