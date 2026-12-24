"""Route context for API request configuration.

This module provides the RouteContext dataclass for consolidating
debug and session parameters across route functions.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import httpx

# Avoid direct imports from crew_logger in library code


@dataclass
class RouteContext:
    """Context object for route function execution.

    Consolidates debugging, session, and cache control parameters that are
    commonly passed to route functions and get_data calls.

    Attributes:
        session: Optional httpx client session for connection reuse
        debug_api: Enable detailed API request/response logging
        debug_num_stacks_to_drop: Number of stack frames to drop in debug output
        parent_class: Optional parent class name for debugging context
        log_level: Optional log level for the request
        dry_run: If True, return request parameters without executing the API call
        is_follow_redirects: Follow HTTP redirects (default: True)
        reuse_session: Reuse one pooled httpx session per auth so TCP/TLS
            handshakes are amortized across many calls (default: True). Safe —
            httpx connection pools are concurrency-safe.
        cache_responses: Cache GET responses (and invalidate on writes) so
            multi-step reads don't re-fetch the same request (default: False).
            Opt-in: heuristic URL invalidation can serve stale reads in
            write-heavy flows, so it is off unless you know your reads repeat.
        invalidate_cache: Invalidate cache before this request (default: False)
        is_verify: SSL certificate verification (default: False)
        cache_config: Optional cache configuration dict
        is_log_client: When False, suppress log_call output for client layer (get_data, get_data_stream). None = do not override.
        is_log_route: When False, suppress log_call output for route layer. None = do not override.
        is_log_class: When False, suppress log_call output for class layer. None = do not override.
    """

    session: httpx.AsyncClient | None = None
    debug_num_stacks_to_drop: int = 1  # Explicit default
    parent_class: str | None = None
    # Use string log level to avoid tight coupling to crew_logger types.
    # Conversion to enums should be handled within logging wrappers/decorators.
    log_level: str | None = None
    debug_api: bool = False  # Explicit default
    dry_run: bool = False  # Explicit default
    is_follow_redirects: bool = True  # Explicit default

    # Connection reuse: pool one httpx session per auth (handshake amortization).
    # Safe and on by default; this is the win for bulk operations.
    reuse_session: bool = True

    # Response caching: cache GET bodies + invalidate on writes. OFF by default —
    # opt-in for read-heavy multi-step flows (stale-read risk otherwise).
    cache_responses: bool = False
    invalidate_cache: bool = False

    # Session configuration
    is_verify: bool = False
    cache_config: dict | None = None

    # Optional per-request logger sink (ColoredLoggerProtocol-shaped: async
    # info/warning/debug/error). When set, MCP tool calls route domolibrary logs
    # to the calling client instead of only the global logger. Typed Any to
    # avoid importing the logging package (and pulling in crew_logger) into the client.
    logger: Any = None

    # Per-layer logging: when False, suppress log_call output for that layer.
    # None = do not override (respect decorator/default).
    is_log_client: bool | None = None
    is_log_route: bool | None = None
    is_log_class: bool | None = None

    @classmethod
    def build_context(
        cls,
        context: RouteContext | None = None,
        **kwargs,
    ) -> RouteContext:
        """Build RouteContext from either existing context or individual parameters.

        This helper allows route functions to accept either a pre-built context
        or individual parameters, enabling clean signatures.

        Args:
            context: Optional pre-built RouteContext
            **kwargs: Individual context parameters (session, debug_api, debug_num_stacks_to_drop,
                    parent_class, log_level, dry_run)

        Returns:
            RouteContext built from provided parameters

        Example:
            >>> # In a route function
            >>> def my_route(auth, *, context=None, **context_kwargs):
            ...     context = build_context(context, **context_kwargs)
            ...     res = await get_data(auth=auth, url=url, context=context)
        """
        # Copy an existing context rather than mutating it in place. Mutating a
        # caller's shared context poisoned it across multi-call flows: a
        # temporary session stamped here (e.g. inside looper) would later be
        # closed, breaking every subsequent request that reused the same context
        # ("Cannot send a request, as the client has been closed" — issue #1464).
        context = RouteContext() if context is None else replace(context)

        # Update context attributes from kwargs if provided
        # For boolean values, allow False to be set explicitly
        for key, value in kwargs.items():
            if hasattr(context, key) and value is not None:
                setattr(context, key, value)

        return context
