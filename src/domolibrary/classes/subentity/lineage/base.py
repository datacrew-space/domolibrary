"""Base lineage class and registry for Domo entity lineage handling.

This module contains the core DomoLineage abstract base class and the
registry system for mapping entity types to lineage handlers.
"""

from __future__ import annotations

__all__ = [
    "_LINEAGE_REGISTRY",
    "_LINEAGE_TYPE_REGISTRY",
    "DomoLineage",
    "FederatedLineageAuthRequiredError",
    "PublisherResolution",
    "get_lineage_type",
    "register_lineage",
    "register_lineage_type",
]

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from domolibrary.base.base import DomoBase
from domolibrary.utils.convert import convert_snake_to_pascal

from ....auth.base import DomoAuth
from ....base.exceptions import ClassError, DomoError
from ....client.context import RouteContext
from ....routes.datacenter import core as datacenter_routes_core
from ....utils import chunk_execution as dmce
from ....utils.logging.colored_logger import get_colored_logger
from .federation_context import FederationContext
from .lineage_link import (
    DomoLineage_Link,
    _get_lineage_link_class,
    _map_entity_type,
)
from .publish_models import GapReason, LineageGap

logger = get_colored_logger()  # Get existing global logger


@dataclass
class PublisherResolution:
    """Result of resolving a publisher entity, with optional intermediate entities.

    Attributes:
        entity: The resolved publisher-side entity (e.g., a card or dataset), or None.
        intermediate_entities: Entities between the publication and the resolved
            entity in the lineage chain (e.g., a page when a card is published
            indirectly as part of a page).
    """

    entity: Any | None = None
    intermediate_entities: list[Any] = field(default_factory=list)


class FederatedLineageAuthRequiredError(ClassError):
    """Raised when federated lineage is requested without publisher auth.

    .. deprecated::
        This exception is no longer raised internally. Partial-lineage
        situations are now handled by logging a warning instead.
        Kept for backward-compatible ``except`` clauses in downstream code.
    """

    def __init__(
        self,
        *,
        entity_id: str,
        entity_type: str,
        domo_instance: str | None,
        partial_lineage: list[DomoLineage_Link] | None = None,
    ):
        self.partial_lineage = partial_lineage or []
        super().__init__(
            message=(
                "Federated lineage requires parent_auth or parent_auth_retrieval_fn to"
                " retrieve publisher-side dependencies."
            ),
            entity_id=entity_id,
            parent_class=entity_type,
            domo_instance=domo_instance,
        )


# ============================================================================
# Registry and Decorator for Lineage Type Registration
# ============================================================================

# Registry to store lineage type strings mapped by parent class names
_LINEAGE_TYPE_REGISTRY: dict[str, str] = {}


def register_lineage_type(*class_names: str, lineage_type: str):
    """Decorator to register lineage type for entity classes.

    This decorator registers one or more entity class names with their
    corresponding lineage type string (e.g., "DATAFLOW", "DATA_SOURCE", "PAGE").

    Args:
        *class_names: One or more class names that should use this lineage type
        lineage_type: The lineage type string (e.g., "DATAFLOW", "DATA_SOURCE")

    Example:
        @register_lineage_type("DomoDataflow", lineage_type="DATAFLOW")
        @dataclass
        class DomoDataflow(DomoEntity_w_Lineage):
            ...
    """

    def decorator(cls):
        for class_name in class_names:
            _LINEAGE_TYPE_REGISTRY[class_name] = lineage_type
        return cls

    return decorator


def get_lineage_type(class_name: str) -> str:
    """Get the lineage type string for a given class name.

    Args:
        class_name: The class name to look up

    Returns:
        The lineage type string (e.g., "DATAFLOW", "DATA_SOURCE")

    Raises:
        ValueError: If the class name is not registered
    """
    lineage_type = _LINEAGE_TYPE_REGISTRY.get(class_name)
    if lineage_type is None:
        raise ValueError(
            f"No lineage type registered for class '{class_name}'. "
            f"Known classes: {sorted(_LINEAGE_TYPE_REGISTRY.keys())}"
        )
    return lineage_type


# ============================================================================
# Registry and Decorator for Lineage Classes
# ============================================================================

# Registry to store lineage classes mapped by parent class names
_LINEAGE_REGISTRY: dict[str, type[DomoLineage]] = {}


def register_lineage(*parent_class_names: str):
    """Decorator to register a DomoLineage subclass for parent class names.

    Args:
        *parent_class_names: One or more parent class names that should use this lineage class

    Example:
        @register_lineage("DomoPage", "DomoPage_Default")
        @dataclass
        class DomoLineage_Page(DomoLineage):
            ...
    """

    def decorator(cls: type[DomoLineage]) -> type[DomoLineage]:
        for parent_class_name in parent_class_names:
            _LINEAGE_REGISTRY[parent_class_name] = cls
        return cls

    return decorator


@dataclass
class DomoLineage(DomoBase):
    """Lineage handler for Domo entities.

    The `parent` attribute refers to the entity that this lineage is based off of
    (the entity we're getting lineage for). This matches the `from_parent()` method.

    Note: `parent` is NOT a dependency. Dependencies are what the parent entity
    depends on (upstream entities), and are returned by the `get()` method.
    """

    auth: DomoAuth = field(repr=False)

    parent: Any = field(
        repr=False,
        default=None,
        metadata={
            "description": "The entity this lineage is based off of (not a dependency). "
            "This is the entity we're getting lineage for."
        },
    )

    lineage: list[DomoLineage_Link] = field(repr=False, default_factory=list)

    immediate_dependencies: list[DomoLineage_Link] = field(
        repr=False,
        default_factory=list,
        metadata={
            "description": "The direct/first-level dependencies of the parent entity. "
            "Populated by _get_immediate_dependencies() - entity-type specific logic."
        },
    )

    immediate_dependents: list[DomoLineage_Link] = field(
        repr=False,
        default_factory=list,
        metadata={
            "description": "The direct/first-level dependents of the parent entity. "
            "Populated by _get_immediate_dependents() - entity-type specific logic."
        },
    )

    downstream_lineage: list[DomoLineage_Link] = field(
        repr=False,
        default_factory=list,
        metadata={
            "description": "Downstream lineage links (dependents). "
            "Populated by get_downstream() — entities that depend on this entity."
        },
    )

    _seen_link_keys: set[tuple[str, str]] = field(
        default_factory=set, repr=False, init=False
    )

    _cached_lineage_params: dict[str, Any] | None = field(
        default=None, repr=False, init=False
    )

    _lineage_cache: dict[
        tuple[Any, ...], tuple[list[DomoLineage_Link], list[LineageGap]]
    ] = field(default_factory=dict, repr=False, init=False)

    gaps: list[LineageGap] = field(
        default_factory=list,
        repr=False,
        init=False,
        metadata={"description": "What the last trace skipped, and why."},
    )

    # Include important fields in serialization
    __serialize_properties__: ClassVar[tuple[str, ...]] = (
        "parent_type",
        "lineage",
        "immediate_dependencies",
        "immediate_dependents",
        "downstream_lineage",
        "Federation",
        "is_federated",
        "is_published",
        "gaps",
        "is_complete",
    )

    Federation: Any = field(default=None, repr=False, init=False)

    @property
    def parent_type(self) -> str:
        """Return the lineage type string for this lineage's parent entity."""
        if not self.parent:
            raise ValueError("Parent must be set to determine lineage type")
        return get_lineage_type(self.parent.__class__.__name__)

    @property
    def is_federated(self) -> bool:
        """Check if the parent entity is federated.

        Returns:
            bool: True if parent entity is federated, False otherwise
        """
        if not self.parent:
            return False
        return hasattr(self.parent, "is_federated") and self.parent.is_federated

    @property
    def is_published(self) -> bool:
        """Check if entity has been identified as published.

        Returns:
            bool: True if Federation attribute exists and indicates published state
        """
        return self.Federation is not None and self.Federation.is_published

    @property
    def is_complete(self) -> bool:
        """False when the last trace skipped something; see ``gaps``."""
        return not self.gaps

    async def _add_gaps(self, gaps: list[LineageGap]) -> None:
        """List what a trace skipped, once each, and warn about it."""
        for gap in gaps:
            if gap not in self.gaps:
                self.gaps.append(gap)
                await logger.warning(f"Incomplete lineage: {gap}")

    async def _record_gap(
        self,
        reason: GapReason,
        detail: str,
        *,
        entity_type: str | None = None,
        entity_id: str | None = None,
    ) -> None:
        """Record one gap; it is about the parent unless another entity is named."""
        await self._add_gaps(
            [
                LineageGap(
                    reason=reason,
                    entity_type=entity_type or self.parent.entity_type,
                    entity_id=str(entity_id or self.parent.id),
                    detail=detail,
                )
            ]
        )

    def to_dict(  # noqa: C901
        self, override_fn: Callable | None = None, return_snake_case: bool = False
    ) -> dict:
        """Serialize lineage without circular dependency expansion."""
        if override_fn:
            return override_fn(self)

        def _format_key(key: str) -> str:
            return key if return_snake_case else convert_snake_to_pascal(key)

        def _serialize_entity(entity: Any) -> Any:
            if entity is None:
                return None
            if hasattr(entity, "to_dict") and callable(entity.to_dict):
                return entity.to_dict(return_snake_case=return_snake_case)
            return entity

        def _serialize_link(link: DomoLineage_Link) -> dict:
            payload = {
                _format_key("id"): link.id,
                _format_key("type"): link.type,
            }

            if link.entity:
                payload[_format_key("entity")] = _serialize_entity(link.entity)

            if link.dependencies:
                payload[_format_key("dependencies")] = [
                    {
                        _format_key("id"): dep.id,
                        _format_key("type"): dep.type,
                    }
                    for dep in link.dependencies
                ]

            if link.dependents:
                payload[_format_key("dependents")] = [
                    {
                        _format_key("id"): dep.id,
                        _format_key("type"): dep.type,
                    }
                    for dep in link.dependents
                ]

            return payload

        parent_payload = None
        if self.parent is not None:
            parent_payload = {
                _format_key("id"): getattr(self.parent, "id", None),
                _format_key("type"): getattr(self.parent, "entity_type", None),
                _format_key("name"): getattr(
                    self.parent,
                    "name",
                    getattr(self.parent, "title", None),
                ),
            }

        federation_payload = None
        if self.Federation is not None:
            if hasattr(self.Federation, "to_dict") and callable(
                self.Federation.to_dict
            ):
                federation_payload = self.Federation.to_dict(
                    return_snake_case=return_snake_case
                )
            else:
                federation_payload = self.Federation

        result = {
            _format_key("parent"): parent_payload,
            _format_key("parent_type"): self.parent_type if self.parent else None,
            _format_key("lineage"): [_serialize_link(link) for link in self.lineage],
            _format_key("immediate_dependencies"): [
                _serialize_link(link) for link in self.immediate_dependencies
            ],
            _format_key("immediate_dependents"): [
                _serialize_link(link) for link in self.immediate_dependents
            ],
            _format_key("federation"): federation_payload,
            _format_key("is_federated"): self.is_federated,
            _format_key("is_published"): self.is_published,
            _format_key("gaps"): [
                gap.to_dict(return_snake_case=return_snake_case) for gap in self.gaps
            ],
            _format_key("is_complete"): self.is_complete,
        }

        if self.downstream_lineage:
            result[_format_key("downstream_lineage")] = [
                _serialize_link(link) for link in self.downstream_lineage
            ]

        return result

    async def _get_immediate_dependencies(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Get the entity's immediate (first-level) dependencies.

        This is the hook for entity-type specific lineage logic:
        - Dataset: parent dataset or dataflow (via datacenter API)
        - Card: datasets powering the card (via datacenter API)
        - Page: cards on the page (via Layout API)
        - Publication/Subscription: complex content aggregation

        Subclasses override this method to customize dependency discovery.

        Returns:
            List of immediate dependency links (max_depth=1 concept)
        """

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        lineage = await self.get_datacenter_lineage(
            session=session,
            debug_api=debug_api,
            return_raw=return_raw,
            traverse_up=True,
            context=context,
        )

        # Find the root entity's node and return its dependencies
        # Use str() for consistent type comparison
        root_link = next(
            (
                link
                for link in lineage
                if str(link.id) == str(self.parent.id) and link.type == self.parent_type
            ),
            None,
        )

        if root_link is None:
            await logger.warning(
                f"Root entity not found in lineage response: "
                f"id={self.parent.id}, type={self.parent_type}"
            )
            await self._record_gap(
                GapReason.NOT_IN_LINEAGE, "Domo's lineage response omits it"
            )
            return []

        return root_link.dependencies

    async def _get_immediate_dependents(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Get the entity's immediate (first-level) dependents.

        This is the counterpart to _get_immediate_dependencies, retrieving
        downstream entities that depend on this entity.

        This is the hook for entity-type specific lineage logic:
        - Dataset: cards/dataflows that use this dataset (via datacenter API)
        - Card: dashboards/pages containing this card (via datacenter API)
        - Dataflow: datasets produced by this dataflow (via datacenter API)

        Subclasses can override this method to customize dependent discovery.

        Returns:
            List of immediate dependent links (downstream entities)
        """

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        # Call datacenter lineage with traverse_down=True to get dependents
        res = await datacenter_routes_core.get_lineage_upstream(
            auth=self.parent.auth,
            entity_type=self.parent_type,
            entity_id=self.parent.id,
            max_depth=1,
            traverse_up=False,
            traverse_down=True,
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

        # Process all top-level nodes in the response
        all_nodes = []
        for key, node_data in res.response.items():  # noqa: B007
            if (
                isinstance(node_data, dict)
                and "id" in node_data
                and "type" in node_data
            ):
                all_nodes.append(node_data)

        dx_classes = await dmce.gather_with_concurrency(
            *[_get_entity_from_dict(obj) for obj in all_nodes],
            n=30,
        )

        lineage = list(dx_classes)

        # Find the root entity's node and return its dependents
        root_link = next(
            (
                link
                for link in lineage
                if str(link.id) == str(self.parent.id) and link.type == self.parent_type
            ),
            None,
        )

        if root_link is None:
            await logger.warning(
                f"Root entity not found in lineage response: "
                f"id={self.parent.id}, type={self.parent_type}"
            )
            await self._record_gap(
                GapReason.NOT_IN_LINEAGE, "Domo's lineage response omits it"
            )
            return []

        return root_link.dependents

    @classmethod
    async def get_lineage_from_entity(
        cls,
        entity,
        auth: DomoAuth = None,
        check_is_published: bool = False,
        parent_auth_retrieval_fn: Callable | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        max_subscriptions_to_check: int | None = None,
    ):
        """Create a DomoLineage instance from an entity.

        Args:
            entity: The entity to create lineage for
            auth: Authentication object (defaults to entity.auth)
            check_is_published: If True, check if entity is published and populate Federation context
            parent_auth_retrieval_fn: Function to retrieve parent instance auth for federated entities
            session: HTTP client session
            debug_api: Enable API debug logging
            max_subscriptions_to_check: Limit subscription search scope

        Returns:
            DomoLineage instance with optional Federation context populated
        """
        parent_class_name = entity.__class__.__name__
        lineage_class = _LINEAGE_REGISTRY.get(parent_class_name)

        if lineage_class is None:
            raise ValueError(
                f"No lineage class registered for parent type: {parent_class_name}. "
                f"Known types: {sorted(_LINEAGE_REGISTRY.keys())}"
            )

        lineage = lineage_class(
            auth=auth or entity.auth,
            parent=entity,
        )

        if check_is_published:
            await lineage.check_is_published(
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                session=session,
                debug_api=debug_api,
                max_subscriptions_to_check=max_subscriptions_to_check,
            )

        return lineage

    @classmethod
    def from_parent(cls, parent, auth: DomoAuth = None):
        """Create a DomoLineage instance from a parent entity synchronously.

        This is a simple factory for synchronous initialization (e.g., __post_init__).
        For async usage with publish checking, use get_lineage_from_entity() instead.
        """
        parent_class_name = parent.__class__.__name__
        lineage_class = _LINEAGE_REGISTRY.get(parent_class_name)

        if lineage_class is None:
            raise ValueError(
                f"No lineage class registered for parent type: {parent_class_name}. "
                f"Known types: {sorted(_LINEAGE_REGISTRY.keys())}"
            )

        return lineage_class(
            auth=auth or parent.auth,
            parent=parent,
        )

    async def get_datacenter_lineage(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        max_depth: int | None = None,
        traverse_up: bool = True,
        traverse_down: bool = False,
        populate_self: bool = True,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Query the datacenter lineage API and return ALL nodes.

        Returns all nodes from the lineage API response as DomoLineage_Link objects.
        Each node includes its nested parent/child relationships.

        Args:
            session: HTTP session for reuse
            debug_api: Enable API debug logging
            return_raw: Return raw response
            max_depth: Maximum lineage depth
            traverse_up: Whether to traverse upstream (dependencies). Default True.
            traverse_down: Whether to traverse downstream (dependents). Default False
                for backward compatibility.
            populate_self: If True (default), set self.lineage = result. If False,
                return the result without mutating self.lineage. Use False when
                calling from get_downstream() to avoid overwriting upstream lineage.
            context: Route context for API configuration
            **context_kwargs: Additional context parameters
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await datacenter_routes_core.get_lineage_upstream(
            auth=self.parent.auth,
            entity_type=self.parent_type,
            entity_id=self.parent.id,
            max_depth=max_depth,
            traverse_up=traverse_up,
            traverse_down=traverse_down,
            context=context,
        )

        if return_raw:
            return res

        await logger.debug(
            f"get_datacenter_lineage: {len(res.response)} nodes in response"
        )

        result = [
            DomoLineage_Link.from_dict(
                lineage_api_obj=lineage_api_obj,
                auth=self.auth,
            )
            for lineage_api_obj in res.response.values()
        ]

        # Load entities for all links
        for link in result:
            try:
                link.entity = await link.get_entity(
                    context=context, debug_api=debug_api
                )
            except DomoError as e:
                await self._record_gap(
                    GapReason.ENTITY_NOT_LOADED,
                    str(e),
                    entity_type=link.type,
                    entity_id=link.id,
                )

        await logger.debug(
            f"get_datacenter_lineage: {len(result)} links created, "
            f"{sum(1 for link in result if link.entity)} entities loaded"
        )

        if populate_self:
            self.lineage = result

        return result

    async def get_downstream(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        max_depth: int = 1,
        *,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Get downstream lineage (dependents) for this entity.

        Returns entities that depend on this entity — the "impact" direction.
        Default max_depth=1 for safety (popular datasets may have 1000+ dependents).

        When the parent entity is published (has Federation.is_published),
        federated dependents on subscriber instances are also discovered and
        appended to the root link's dependents.

        Args:
            session: HTTP session for reuse
            debug_api: Enable API debug logging
            return_raw: Return raw response
            max_depth: Maximum downstream depth (default 1 for safety)
            parent_auth: Authentication for publisher instance (for federation)
            parent_auth_retrieval_fn: Callable to retrieve publisher auth by domain
            context: Route context for API configuration
            **context_kwargs: Additional context parameters

        Returns:
            List of downstream lineage links
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        self.gaps = []
        result = await self.get_datacenter_lineage(
            session=session,
            debug_api=debug_api,
            return_raw=return_raw,
            traverse_down=True,
            traverse_up=False,
            populate_self=False,
            max_depth=max_depth,
            context=context,
        )

        # Find the root link (matching self.parent.id and self.parent_type)
        root_link = next(
            (
                link
                for link in result
                if str(link.id) == str(self.parent.id) and link.type == self.parent_type
            ),
            None,
        )

        if root_link is not None:
            self.immediate_dependents = root_link.dependents

        # Augment with federated dependents if the entity is published
        if parent_auth or parent_auth_retrieval_fn:
            result = await self._connect_federated_dependents(
                result,
                parent_auth=parent_auth,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                session=session,
                debug_api=debug_api,
                context=context,
                **context_kwargs,
            )

            # Re-derive root_link and immediate_dependents after federation
            # augmentation may have added dependents to the root link.
            root_link = next(
                (
                    link
                    for link in result
                    if str(link.id) == str(self.parent.id)
                    and link.type == self.parent_type
                ),
                None,
            )
            if root_link is not None:
                self.immediate_dependents = root_link.dependents
        elif self.is_published:
            await self._record_gap(
                GapReason.NO_PUBLISHER_AUTH,
                "published: subscriber-side dependents need publisher auth",
            )

        self.downstream_lineage = result

        return self.downstream_lineage

    async def get_impact(
        self,
        max_depth: int = 1,
        entity_types: list[str] | None = None,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[Any]:
        """Get flat list of all downstream entities (blast radius).

        Returns deduplicated entities, optionally filtered by type.
        Default max_depth=1 for safety.

        Args:
            max_depth: Maximum downstream depth (default 1 for safety)
            entity_types: Optional list of entity type strings to filter by
                (e.g. ["DATA_SOURCE", "DATAFLOW"]). If None, all types are included.
            session: HTTP session for reuse
            debug_api: Enable API debug logging
            context: Route context for API configuration
            **context_kwargs: Additional context parameters

        Returns:
            Deduplicated list of downstream entities, optionally filtered by type
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        await self.get_downstream(
            max_depth=max_depth,
            session=session,
            debug_api=debug_api,
            context=context,
            **context_kwargs,
        )

        # Extract entities from all links, skipping links where entity is None
        seen: set[tuple[str, str]] = set()
        entities: list[Any] = []

        for link in self.downstream_lineage:
            if link.entity is None:
                continue

            # Exclude the parent entity itself from the blast radius
            if str(link.entity.id) == str(self.parent.id):
                continue

            entity_key = (
                str(link.entity.id),
                getattr(link.entity, "entity_type", "") or "",
            )

            if entity_key in seen:
                continue

            seen.add(entity_key)

            if entity_types is not None:  # noqa: SIM102
                if getattr(link.entity, "entity_type", "") not in entity_types:
                    continue

            entities.append(link.entity)

        return entities

    def _build_cache_key(
        self,
        *,
        parent_auth: DomoAuth | None,
        parent_auth_retrieval_fn: Callable | None,
        return_raw: bool,
    ) -> dict[str, Any]:
        """Create a hashable cache key for lineage requests."""

        return {
            "has_parent_auth": bool(parent_auth or parent_auth_retrieval_fn),
            "return_raw": return_raw,
        }

    def _lineage_key(self, link: DomoLineage_Link) -> tuple[str, str]:
        return (str(link.id), link.type)

    def _merge_lineage_links(
        self, *lineage_groups: list[DomoLineage_Link]
    ) -> list[DomoLineage_Link]:
        """Merge multiple lineage groups, unioning deps/dependents on duplicates."""
        lineage_map: dict[tuple[str, str], DomoLineage_Link] = {}
        for group in lineage_groups:
            for link in group:
                key = self._lineage_key(link)
                existing = lineage_map.get(key)
                if existing is None:
                    lineage_map[key] = link
                else:
                    # Union dependencies and dependents from duplicate onto first
                    existing_dep_keys = {
                        self._lineage_key(d) for d in existing.dependencies
                    }
                    for dep in link.dependencies:
                        if self._lineage_key(dep) not in existing_dep_keys:
                            existing.dependencies.append(dep)
                            existing_dep_keys.add(self._lineage_key(dep))

                    existing_dnt_keys = {
                        self._lineage_key(d) for d in existing.dependents
                    }
                    for dnt in link.dependents:
                        if self._lineage_key(dnt) not in existing_dnt_keys:
                            existing.dependents.append(dnt)
                            existing_dnt_keys.add(self._lineage_key(dnt))
        return list(lineage_map.values())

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
                    await self._record_gap(
                        GapReason.UNSUPPORTED,
                        "it has no lineage handler to trace it with",
                        entity_type=link.type,
                        entity_id=link.id,
                    )
                    continue
                # get() has already traced the parent, and recorded what it missed.
                if entity_lineage is self:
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
                except (DomoError, ValueError, httpx.HTTPStatusError) as exc:
                    await self._record_gap(
                        GapReason.REQUEST_REFUSED,
                        f"publisher trace failed: {exc}",
                        entity_type=link.type,
                        entity_id=link.id,
                    )
                    continue

                await self._add_gaps(list(entity_lineage.gaps))
                if not fed_links:
                    continue

                lineage = self._merge_lineage_links(lineage, fed_links)
                link_by_id = {str(lk.id): lk for lk in lineage}

                pub_ds_id = self._trace_subscription_chain(link, "DATA_SOURCE")
                if pub_ds_id and pub_ds_id in link_by_id:
                    self._add_direct_link(link, link_by_id[pub_ds_id])
                else:
                    await self._record_gap(
                        GapReason.NO_MATCH,
                        "no publisher dataset found for it",
                        entity_type=link.type,
                        entity_id=link.id,
                    )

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

    def _build_lineage_cache_key(
        self,
        *,
        max_depth: int,
        parent_auth: DomoAuth | None,
        parent_auth_retrieval_fn: Callable | None,
        return_raw: bool,
    ) -> tuple[Any, ...]:
        return (
            str(self.parent.id) if self.parent else None,
            self.parent_type if self.parent else None,
            max_depth,
            bool(parent_auth or parent_auth_retrieval_fn),
            return_raw,
        )

    async def _connect_federated_dependents(  # noqa: C901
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
        """Link a published entity to its subscriber-side dependents.

        Counterpart to `_connect_federated_entities` which walks the
        subscription chain **upward** (subscriber → publisher).  This method
        walks the chain **downward** (publisher → publication → subscription
        → subscriber entities) to answer the question: *"Who is consuming my
        published content?"*

        Steps:
        1. Check if the parent entity is published (``Federation.is_published``).
        2. Walk the publication's subscriptions to find subscriber entities.
        3. For each subscription, resolve the subscriber entity that
           corresponds to ``self.parent``.
        4. Add the subscriber entity as a downstream dependent on the root
           link.

        If the entity is not published or federation lookup fails, the
        original ``lineage`` list is returned unchanged.
        """
        # Quick exit: not published → no federated dependents
        if not self.is_published:
            return lineage

        # Find the root link (the entity we're getting downstream for)
        root_link = next(
            (
                link
                for link in lineage
                if str(link.id) == str(self.parent.id) and link.type == self.parent_type
            ),
            None,
        )

        # If root link is not in the lineage result, build one so we can
        # attach federated dependents to it.
        if root_link is None:
            root_link = self._build_root_link(
                dependencies=[],
                dependents=[],
            )
            lineage.append(root_link)

        federation = self.Federation
        if federation is None:
            return lineage

        # Resolve publisher auth so we can call the publisher instance APIs
        try:
            publisher_auth = await federation.get_publisher_auth(
                parent_auth=parent_auth,
                context=context,
                **context_kwargs,
            )
        except (ValueError, DomoError, httpx.HTTPStatusError) as exc:
            await self._record_gap(
                GapReason.NO_PUBLISHER_AUTH,
                f"subscriber-side dependents not read: {exc}",
            )
            return lineage

        # Fetch the parent publication (with content details for subscriber
        # entity resolution)
        try:
            publication = await federation.get_parent_publication(
                parent_auth=publisher_auth,
                context=context,
                **context_kwargs,
            )
        except (ValueError, DomoError, httpx.HTTPStatusError) as exc:
            await self._record_gap(
                GapReason.REQUEST_REFUSED, f"publication not read: {exc}"
            )
            return lineage

        if not publication:
            await self._record_gap(
                GapReason.REQUEST_REFUSED, "publication not returned"
            )
            return lineage

        # Build the publication link for the downstream chain
        publication_link = _get_lineage_link_class("PUBLICATION")(
            auth=publisher_auth,
            id=str(publication.id),
            entity=publication,
            _type="PUBLICATION",
            dependencies=[],
            dependents=[],
        )

        # Discover subscriptions for this publication
        subscription = federation.subscription
        if not subscription:
            await self._record_gap(
                GapReason.NO_SUBSCRIPTION,
                "published, but its subscription is unknown",
            )
            return lineage

        # Build the subscription link
        subscription_link = _get_lineage_link_class("SUBSCRIPTION")(
            auth=self.auth,
            id=str(subscription.id),
            entity=subscription,
            _type="SUBSCRIPTION",
            dependencies=[publication_link],
            dependents=[],
        )
        publication_link.dependents = [subscription_link]

        # Resolve subscriber entities from the publication's content details.
        # Each subscriber entity that corresponds to self.parent is a
        # federated dependent.
        subscriber_domain = subscription.subscriber_domain

        try:
            content_res = await publication.get_content_details(
                subscriber_domain=subscriber_domain,
                context=context,
            )
        except (DomoError, ValueError, httpx.HTTPStatusError) as exc:
            await self._record_gap(
                GapReason.REQUEST_REFUSED,
                f"association rows of publication {publication.id} not read: {exc}",
            )
            return lineage

        # Match subscriber entities that correspond to self.parent
        normalized_entity_type = (self.parent.entity_type or "").upper()
        acceptable_content_types = {normalized_entity_type}
        if normalized_entity_type in ("DATA_SOURCE", "DATASET"):
            acceptable_content_types.update({"DATA_SOURCE", "DATASET"})

        subscriber_entity_links: list[DomoLineage_Link] = []
        parent_is_subscriber = False
        unnamed_rows = 0

        if hasattr(content_res, "response") and content_res.response:
            for item in content_res.response:
                content_type = (item.get("contentType") or "").upper()
                subscriber_obj_id = item.get("subscriberObjectId")

                if content_type in acceptable_content_types and not subscriber_obj_id:
                    unnamed_rows += 1

                if content_type in acceptable_content_types and subscriber_obj_id:
                    # The parent's own row: it is the subscriber's copy, so it
                    # is not a dependent of itself.
                    if str(subscriber_obj_id) == str(self.parent.id):
                        parent_is_subscriber = True
                        continue

                    # Build a link for the subscriber entity
                    link_type = _map_entity_type(content_type)
                    link_cls = _get_lineage_link_class(link_type)
                    sub_entity_link = link_cls(
                        auth=self.auth,
                        id=str(subscriber_obj_id),
                        entity=None,  # Lazy — entity loaded on demand
                        _type=link_type,
                        dependencies=[],
                        dependents=[],
                    )
                    subscriber_entity_links.append(sub_entity_link)

        if unnamed_rows:
            await self._record_gap(
                GapReason.NO_MATCH,
                f"{unnamed_rows} association rows name no subscriber object, so "
                "subscriber-side dependents are unknown",
            )

        # Wire subscriber entities as dependents of the subscription link
        subscription_link.dependents = list(subscriber_entity_links)
        for sub_link in subscriber_entity_links:
            sub_link.dependencies = [subscription_link]

        if parent_is_subscriber:
            self._add_direct_link(root_link, subscription_link)

        # Add the federation chain to the lineage result
        federation_links = [publication_link, subscription_link]
        federation_links.extend(subscriber_entity_links)

        # Add subscriber entity links as dependents of the root link
        for sub_link in subscriber_entity_links:
            self._add_direct_link(sub_link, root_link)

        # Merge federation links into the lineage (dedup by id+type)
        lineage = self._merge_lineage_links(lineage, federation_links)

        return lineage  # noqa: RET504

    async def get_federated_lineage(
        self,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        return_raw: bool = False,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        _debug_num_stacks_to_drop: int = 3,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Get lineage for a federated entity.

        Always delegates to trace_publish_lineage() which builds the full chain:
        subscriber → subscription → publication → publisher → publisher lineage.

        If the subscription hasn't been discovered yet, ensure_subscription() is
        called first.  If no subscription is found the entity is not published
        and an empty list is returned.
        """
        self.gaps = []
        return await self._trace_federated(
            session=session,
            debug_api=debug_api,
            parent_auth=parent_auth,
            parent_auth_retrieval_fn=parent_auth_retrieval_fn,
            context=context,
            **context_kwargs,
        )

    async def _trace_federated(
        self,
        *,
        session: httpx.AsyncClient | None,
        debug_api: bool,
        parent_auth: DomoAuth | None,
        parent_auth_retrieval_fn: Callable | None,
        context: RouteContext | None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """``get_federated_lineage`` without resetting the gaps."""
        if not self.parent and (not self.parent_type):
            raise ValueError(
                "Parent must be set. Use from_parent() to create lineage with a parent."
            )

        # Ensure federation context exists
        if not getattr(self.parent, "Federation", None):
            self.parent.enable_federation_support()

        federation = self.parent.Federation

        # Discover subscription if not already known
        if not federation.is_published:
            await federation.ensure_subscription(
                retrieve_parent_auth_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                entity_type=self.parent.entity_type,
                entity_id=str(self.parent.id),
                session=session,
                debug_api=debug_api,
            )

        await self._add_gaps(list(federation.gaps))
        if not federation.subscription:
            await self._record_gap(
                GapReason.NO_SUBSCRIPTION,
                "no subscription lists it, so the publisher was not traced",
            )
            return []

        # Delegate to trace_publish_lineage which builds the full chain
        # (subscriber → subscription → publication → publisher → publisher lineage)
        return await self.trace_publish_lineage(
            publish_helper=federation,
            parent_auth=parent_auth,
            parent_auth_retrieval_fn=parent_auth_retrieval_fn,
            context=context,
            **context_kwargs,
        )

    # ------------------------------------------------------------------
    # Publish-lineage: trace subscriber → subscription → publication
    #                  → publisher entity → publisher entity lineage
    # ------------------------------------------------------------------

    async def _resolve_publisher_entity(
        self,
        *,
        publication,
        publisher_auth: DomoAuth,
        subscriber_domain: str,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> PublisherResolution:
        """Resolve the publisher-side entity that corresponds to self.parent.

        Default implementation uses DomoPublication.get_publisher_entity_for_subscriber
        which handles direct content-detail matching (works for pages, datasets,
        app studio, and any entity whose subscriber-object-id appears directly in
        the publication's content details).

        Subclasses (e.g. DomoLineage_Card) can override this to handle indirect
        publication — for example cards that are published as part of a page.

        Args:
            publication: The DomoPublication from the publisher instance.
            publisher_auth: Auth for the publisher instance.
            subscriber_domain: Subscriber instance domain (e.g. "sub.domo.com").
            context: Route context for API calls.

        Returns:
            PublisherResolution with the resolved entity and any intermediate
            entities (e.g., a page for indirect card publication).
        """
        entity = await publication.get_publisher_entity_for_subscriber(
            subscriber_entity=self.parent,
            subscriber_domain=subscriber_domain,
            include_indirect=False,  # subclass handles indirect
            context=context,
            **context_kwargs,
        )
        return PublisherResolution(entity=entity)

    async def trace_publish_lineage(
        self,
        *,
        publish_helper=None,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        max_depth: int = 100,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Build the full publish-lineage chain for a federated published entity.

        Orchestrates:
        1. Ensure subscription is resolved (via FederationContext).
        2. Resolve publisher auth.
        3. Fetch parent publication.
        4. Call ``_resolve_publisher_entity`` (overridable hook) to find
           the publisher-side entity that corresponds to ``self.parent``.
        5. Fetch the publisher entity's own lineage.
        6. Assemble the chain:
           subscriber entity → subscription → publication → publisher entity
           → publisher entity lineage.

        Subclasses override ``_resolve_publisher_entity`` to customise step 4.
        For example ``DomoLineage_Card`` handles cards that are indirectly
        published via pages.

        Args:
            publish_helper: FederationContext (defaults to ``self.Federation``).
            parent_auth: Explicit publisher auth (alternative to retrieval fn).
            parent_auth_retrieval_fn: Callable(domain) → DomoAuth.
            max_depth: Depth limit for publisher entity lineage.
            context: Route context for API calls.

        Returns:
            Flat list of lineage links representing the full chain.
        """
        # --- 1. Ensure subscription ---
        helper = publish_helper or self.Federation
        if not helper:
            raise ValueError(
                "No federation helper available. "
                "Call check_is_published() first or provide publish_helper."
            )

        subscription = await helper.ensure_subscription(
            retrieve_parent_auth_fn=parent_auth_retrieval_fn,
            parent_auth=parent_auth,
            entity_type=self.parent.entity_type,
            entity_id=str(self.parent.id),
            context=context,
            **context_kwargs,
        )
        if not subscription:
            raise DomoError(
                f"Failed to resolve subscription for published entity "
                f"{self.parent.entity_type}:{self.parent.id}"
            )

        # --- 2. Resolve publisher auth ---
        publisher_auth = await helper.get_publisher_auth(
            parent_auth=parent_auth,
            context=context,
            **context_kwargs,
        )

        # --- 3. Fetch parent publication ---
        publication = await helper.get_parent_publication(
            parent_auth=publisher_auth,
            context=context,
            **context_kwargs,
        )

        # --- 4. Resolve publisher entity (overridable hook) ---
        subscriber_domain = subscription.subscriber_domain
        resolution = await self._resolve_publisher_entity(
            publication=publication,
            publisher_auth=publisher_auth,
            subscriber_domain=subscriber_domain,
            context=context,
            **context_kwargs,
        )
        publisher_entity = resolution.entity
        intermediate_entities = resolution.intermediate_entities
        if not publisher_entity:
            await self._record_gap(
                GapReason.NO_MATCH,
                f"no item of publication {publication.id} matches it",
            )

        # --- 5. Fetch publisher entity lineage ---
        publisher_entity_lineage: list[DomoLineage_Link] = []
        publisher_entity_link = None

        if publisher_entity:
            publisher_entity_lineage = await publisher_entity.Lineage.get(
                return_raw=False,
                max_depth=max_depth,
                context=context,
                **context_kwargs,
            )
            await self._add_gaps(list(publisher_entity.Lineage.gaps))

            # Find the publisher entity's own link within its lineage — it
            # already has the correct direct dependencies wired by
            # get_datacenter_lineage().  Only create a new link as a fallback.
            publisher_entity_link = next(
                (
                    link
                    for link in publisher_entity_lineage
                    if str(link.id) == str(publisher_entity.id)
                ),
                None,
            )

            if publisher_entity_link is None:
                link_type = _map_entity_type(publisher_entity.entity_type)
                link_cls = _get_lineage_link_class(link_type)
                publisher_entity_link = link_cls(
                    auth=publisher_auth,
                    id=str(publisher_entity.id),
                    entity=publisher_entity,
                    _type=None,
                    dependencies=[],
                    dependents=[],
                )

        # --- 5b. Build intermediate links (e.g., page for indirect card publication) ---
        # Intermediate entities sit between publication and publisher_entity.
        # Build in reverse so each link's dependencies point to the next in the chain.
        intermediate_links: list[DomoLineage_Link] = []
        next_dependency = publisher_entity_link

        for intermediate_entity in reversed(intermediate_entities):
            inter_link_type = _map_entity_type(intermediate_entity.entity_type)
            inter_link_cls = _get_lineage_link_class(inter_link_type)
            inter_link = inter_link_cls(
                auth=publisher_auth,
                id=str(intermediate_entity.id),
                entity=intermediate_entity,
                _type=None,
                dependencies=[next_dependency] if next_dependency else [],
                dependents=[],
            )
            if next_dependency:
                next_dependency.dependents = [inter_link]
            intermediate_links.insert(0, inter_link)
            next_dependency = inter_link

        # Determine what the publication link should point to
        publication_first_dep = (
            intermediate_links[0] if intermediate_links else publisher_entity_link
        )

        # --- 6. Assemble the chain ---
        publication_link = _get_lineage_link_class("PUBLICATION")(
            auth=publisher_auth,
            id=str(publication.id),
            entity=publication,
            _type="PUBLICATION",
            dependents=[],
            dependencies=([publication_first_dep] if publication_first_dep else []),
        )

        subscription_link = _get_lineage_link_class("SUBSCRIPTION")(
            auth=self.parent.auth,
            id=str(subscription.id),
            entity=subscription,
            _type="SUBSCRIPTION",
            dependents=[],
            dependencies=[publication_link],
        )

        subscriber_link = _get_lineage_link_class(
            _map_entity_type(self.parent.entity_type)
        )(
            auth=self.parent.auth,
            id=str(self.parent.id),
            entity=self.parent,
            _type=None,
            dependencies=[subscription_link],
            dependents=[],
        )

        # Wire back-pointers
        subscription_link.dependents = [subscriber_link]
        publication_link.dependents = [subscription_link]
        if publication_first_dep:
            publication_first_dep.dependents = [publication_link]

        chain = [
            subscriber_link,
            subscription_link,
            publication_link,
        ]
        chain.extend(intermediate_links)
        # publisher_entity_link is already within publisher_entity_lineage
        # (found by id match), so only extend — don't append separately.
        chain.extend(publisher_entity_lineage)

        return chain

    async def check_is_published(
        self,
        *,
        parent_auth_retrieval_fn: Callable[[str], Any | Awaitable[Any]],
        entity_type: str | None = None,
        entity_id: str | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        max_subscriptions_to_check: int | None = None,
    ) -> bool:
        """Check if this entity is published and populate Federation context.

        Args:
            parent_auth_retrieval_fn: Function to retrieve parent instance auth
            entity_type: Override entity type (defaults to parent.entity_type)
            entity_id: Override entity ID (defaults to parent.id)
            session: HTTP client session
            debug_api: Enable API debug logging
            max_subscriptions_to_check: Limit subscription search scope

        Returns:
            bool: True if entity is published, False otherwise
        """
        if not self.parent:
            raise ValueError(
                "Parent must be set. Use get_lineage_from_entity() to create lineage with a parent."
            )

        # Create or reuse Federation helper
        if self.Federation is None:
            self.Federation = FederationContext(parent=self.parent)

        # Check if already published
        if self.Federation.is_published:
            return True

        # Determine entity type and ID
        content_type = entity_type or self.parent.entity_type
        target_id = entity_id or str(self.parent.id)

        # Perform publish check
        is_published = await self.Federation.check_if_published(
            retrieve_parent_auth_fn=parent_auth_retrieval_fn,
            entity_type=content_type,
            entity_id=target_id,
            session=session,
            debug_api=debug_api,
            max_subscriptions_to_check=max_subscriptions_to_check,
        )

        return is_published  # noqa: RET504

    async def check_is_federated(
        self,
        *,
        check_is_published: bool = False,
        parent_auth_retrieval_fn: Callable[[str], Any | Awaitable[Any]] | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        max_subscriptions_to_check: int | None = None,
    ) -> bool:
        """Check if this entity is federated, optionally check if published.

        Args:
            check_is_published: If True, also check publish state and populate Federation context
            parent_auth_retrieval_fn: Function to retrieve parent instance auth (required if check_is_published=True)
            session: HTTP client session
            debug_api: Enable API debug logging
            max_subscriptions_to_check: Limit subscription search scope

        Returns:
            bool: True if entity is federated, False otherwise
        """
        if not self.parent:
            raise ValueError(
                "Parent must be set. Use get_lineage_from_entity() to create lineage with a parent."
            )

        # Check federation state
        is_federated_entity = (
            hasattr(self.parent, "is_federated") and self.parent.is_federated
        )

        # Optionally check publish state
        if check_is_published and is_federated_entity:
            if not parent_auth_retrieval_fn:
                raise ValueError(
                    "parent_auth_retrieval_fn is required when check_is_published=True"
                )

            await self.check_is_published(
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                session=session,
                debug_api=debug_api,
                max_subscriptions_to_check=max_subscriptions_to_check,
            )

        return is_federated_entity

    async def get(
        self,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        return_raw: bool = False,
        parent_auth: DomoAuth = None,
        parent_auth_retrieval_fn: Callable | None = None,
        max_depth: int = 100,
        lineage_cache: (
            dict[tuple[Any, ...], tuple[list[DomoLineage_Link], list[LineageGap]]]
            | None
        ) = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoLineage_Link]:
        """Get lineage for this entity.

        Args:
            session: HTTP session for reuse
            debug_api: Enable API debug logging
            return_raw: Return raw response
            parent_auth: Authentication for publisher instance
            parent_auth_retrieval_fn: Callable to retrieve publisher auth by domain
            max_depth: Maximum lineage depth (default: 100 for complete upstream lineage)
            context: Route context for API configuration
            **context_kwargs: Additional context parameters

        Returns:
            List of lineage links (default) or LineageGraph (if return_graph=True)

        Raises:
            ClassError: If parent is not set
        """

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        if not self.parent:
            raise ClassError(
                message="Parent must be set. Use from_parent() to create lineage with a parent.",
                cls_instance=self,
            )

        cache = lineage_cache if lineage_cache is not None else self._lineage_cache
        cache_key = self._build_lineage_cache_key(
            max_depth=max_depth,
            parent_auth=parent_auth,
            parent_auth_retrieval_fn=parent_auth_retrieval_fn,
            return_raw=return_raw,
        )

        if cache_key in cache:
            links, gaps = cache[cache_key]
            await logger.debug(
                f"DomoLineage.get: returning cached lineage (len={len(links)})"
            )
            self.lineage = list(links)
            self.gaps = list(gaps)
            self._cached_lineage_params = self._build_cache_key(
                parent_auth=parent_auth,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                return_raw=return_raw,
            )
            return list(self.lineage)

        self._seen_link_keys.clear()
        self.gaps = []

        entity_key = (str(self.parent.id), str(self.parent.entity_type))
        self._seen_link_keys.add(entity_key)

        # Per documented design: get() ALWAYS calls
        # get_datacenter_lineage() first — this is correct for all entity types.
        # If the entity is federated AND auth is provided, additionally traverse
        # the subscription/publication/federation chain via get_federated_lineage().
        await self.get_datacenter_lineage(
            max_depth=max_depth,
            context=context,
            **context_kwargs,
        )

        if not (parent_auth or parent_auth_retrieval_fn):
            upstream = [link.entity for link in self.lineage if link.entity]
            for entity in [self.parent, *upstream]:
                if getattr(entity, "is_federated", False) is True:
                    await self._record_gap(
                        GapReason.NO_PUBLISHER_AUTH,
                        "publisher lineage needs publisher auth",
                        entity_type=entity.entity_type,
                        entity_id=entity.id,
                    )

        if self.is_federated and (parent_auth or parent_auth_retrieval_fn):
            federated_links = await self._trace_federated(
                parent_auth=parent_auth,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                session=session,
                debug_api=debug_api,
                context=context,
                **context_kwargs,
            )
            if federated_links:
                self.lineage = self._merge_lineage_links(
                    list(self.lineage), federated_links
                )

        # Connect federated entities to their publisher counterparts
        if parent_auth or parent_auth_retrieval_fn:
            self.lineage = await self._connect_federated_entities(
                self.lineage,
                parent_auth=parent_auth,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                session=session,
                debug_api=debug_api,
                context=context,
                **context_kwargs,
            )

        self._cached_lineage_params = self._build_cache_key(
            parent_auth=parent_auth,
            parent_auth_retrieval_fn=parent_auth_retrieval_fn,
            return_raw=return_raw,
        )

        cache[cache_key] = (list(self.lineage), list(self.gaps))

        return self.lineage
