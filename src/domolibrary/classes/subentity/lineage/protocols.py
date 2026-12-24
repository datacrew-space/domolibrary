"""Lightweight protocol types to avoid cross-module type imports.

These protocols provide structural typing without introducing runtime
dependencies that can trigger circular imports.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from ....auth.base import DomoAuth


class DomoEntityLineageProtocol(Protocol):
    """Structural interface for lineage-capable entities."""

    id: str | int
    auth: DomoAuth
    entity_type: str
    raw: dict

    @property
    def name(self) -> str: ...


class DomoSubscriptionProtocol(Protocol):
    """Structural interface for subscription objects."""

    id: str
    publication_id: str
    publisher_domain: str


class DomoPublicationProtocol(Protocol):
    """Structural interface for publication objects."""

    id: str

    async def get_content_details(
        self,
        *,
        subscriber_domain: str,
        context: Any | None = None,
        **context_kwargs,
    ) -> Any: ...

    async def match_publisher(
        self,
        *,
        subscriber_entity: DomoEntityLineageProtocol,
        subscriber_domain: str,
        context: Any | None = None,
    ) -> Any: ...

    async def get_publisher_entity_for_subscriber(
        self,
        *,
        subscriber_entity: DomoEntityLineageProtocol,
        subscriber_domain: str,
        match: Any | None = None,
        context: Any | None = None,
        **context_kwargs,
    ) -> DomoEntityLineageProtocol: ...


class FederationContextProtocol(Protocol):
    """Structural interface for federation helpers."""

    subscription: DomoSubscriptionProtocol | None
    is_published: bool

    async def ensure_subscription(
        self,
        *,
        retrieve_parent_auth_fn: (
            Callable[[str], DomoAuth | Awaitable[DomoAuth]] | None
        ) = None,
        parent_auth: DomoAuth | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        **context_kwargs,
    ) -> DomoSubscriptionProtocol | None: ...
