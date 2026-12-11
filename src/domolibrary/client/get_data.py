"""The request pipeline every domolibrary API call flows through.

`get_data()` performs a single HTTP request against a Domo API endpoint
and returns a `domolibrary.client.response.ResponseGetData` — never a raw
`httpx.Response`. Route functions in `domolibrary.routes` are thin wrappers
around this module, and entity classes in `domolibrary.classes` wrap the
routes. If you are debugging *any* domolibrary call, this is where it
actually went over the wire.

What's here:

- `get_data()` — one request in, one `ResponseGetData` out. Handles
  header assembly (`create_headers`), auth session pooling, optional
  response caching, redirect policy, timeouts, and Domo's HTML block
  pages (VPN/allowlist interstitials are detected and raised as
  `GetDataError` instead of surfacing as JSON-decode noise).
- `get_data_stream()` — the streaming variant, for large downloads and
  upload bodies.
- `looper()` — paginated collection retrieval: iterates offset/limit
  pages and aggregates records (`loop_until_end=True` to drain a
  collection), with optional collection-level caching.
- `route_function()` — the decorator every route function uses; builds
  the `RouteContext` from either a pre-built context or keyword
  arguments, so all routes share one signature convention.
- `httpx_session_context()` — async context manager for explicit session
  lifecycle when you want to manage pooling yourself.

## Debugging knobs

All of these are accepted by `get_data` / `looper` directly, and by every
route function via `RouteContext` or `**context_kwargs`:

- `debug_api=True` — log each request at DEBUG as it fires. The request goes
  through the same structured ``http_details`` field as the failure log, with
  the auth headers (and any other credential header) masked before the record
  is built. Response bodies are never logged on this path: only the status,
  content type and body size, because token- and credential-bearing routes
  return secrets in the body and DEBUG records reach every handler (Datadog in
  prod). Use ``return_raw=True`` to inspect a body in-process.
- `dry_run=True` — assemble the request and return it *without sending*;
  the result reports `is_dry_run == True` so a simulated write can't be
  mistaken for a real one.
- `return_raw=True` — keep the raw `httpx.Response` on
  `ResponseGetData.raw_response`.
- `return_on_domo_block=True` — return the block-page response instead of
  raising `GetDataError` (useful for health probes).
- `session=` / `RouteContext.reuse_session` — share, or disable, the
  pooled `httpx.AsyncClient`.

Failures before a response exists (DNS, TLS, timeout) are logged and
raised as `domolibrary.base.exceptions.TransportError` with the original
`httpx` error chained as the cause. Failures *with* a response come back
as `ResponseGetData(is_success=False)` for the route layer to turn into
a typed `domolibrary.base.exceptions.RouteError` subclass.

Domo documents the endpoints this pipeline serves in the
[Domo API Reference](https://developer.domo.com/portal/8ba9aedad3679-ap-is)
— for example the [Datasets API](https://developer.domo.com/portal/35115c5c48927-datasets-api)
and the [Query Dataset API](https://developer.domo.com/portal/daf88698611f8-query-dataset).
"""

import asyncio
import json
from collections.abc import Callable
from contextlib import asynccontextmanager
from functools import wraps
from typing import Any

import httpx

from ..auth import (
    base as dmda,
)
from ..base.exceptions import DomoError, TransportError
from ..utils import chunk_execution as dmce
from ..utils.logging import (
    LogDecoratorConfig,
    ResponseGetDataProcessor,
    get_colored_logger,
    log_call,
)
from ..utils.logging.expected_status import is_expected_status
from . import response as rgd
from .context import RouteContext

__all__ = [
    "GetDataError",
    "LooperError",
    "RouteFunctionResponseTypeError",
    "get_data",
    "get_data_stream",
    "httpx_session_context",
    "looper",
    "route_function",
]

# Initialize colored logger
logger = get_colored_logger()

# Constants
DEFAULT_TIMEOUT = 20
DEFAULT_STREAM_TIMEOUT = 10
STREAM_BODY_PEEK_MAX = 65536


class GetDataError(DomoError):
    """Raised for Domo-specific ``get_data`` failures (e.g. VPN / allowlist HTML)."""

    def __init__(
        self,
        message: str,
        url: str,
        response: rgd.ResponseGetData | None = None,
    ) -> None:
        super().__init__(message=message, domo_instance=url)
        self.response = response


def _body_may_contain_domo_html_block_page(content_type: str, text: str) -> bool:
    """True when ``text`` might be an HTML block page (not JSON API payloads).

    JSON bodies can embed source that mentions the block-page title; callers must
    skip this check when the response is clearly JSON (content-type or leading ``{``/``[``).
    """
    ct = (content_type or "").lower()
    if "application/json" in ct:
        return False
    head = text.lstrip()[:1] if text else ""
    return head not in "{["


def _response_may_contain_domo_html_block_page(response: httpx.Response) -> bool:
    """True only when the body might be Domo's HTML block page (not JSON APIs)."""
    return _body_may_contain_domo_html_block_page(
        response.headers.get("content-type") or "", response.text
    )


def _request_expects_json_response(request_headers: dict) -> bool:
    """True when default Domo API headers expect a JSON response body."""
    ct = (
        request_headers.get("Content-Type") or request_headers.get("content-type") or ""
    ).lower()
    accept = (request_headers.get("accept") or "").lower()
    return "application/json" in ct or "application/json" in accept


def _response_content_type_indicates_json(content_type: str) -> bool:
    return "application/json" in (content_type or "").lower()


def _detect_domo_block_kind(text: str, status_code: int) -> str | None:
    if "<title>Domo - Blocked</title>" in text:
        return "vpn"
    if status_code == 303 and "whitelist/blocked" in text:
        return "allowlist"
    return None


def _apply_expected_json_mismatch_failure(
    result: rgd.ResponseGetData,
    request_headers: dict,
    *,
    domo_block: str | None = None,
) -> None:
    """Set ``is_success`` / ``additional_information`` when JSON was expected but body/CT disagrees."""
    info = dict(result.additional_information or {})
    if domo_block is not None:
        info["domo_block"] = domo_block
        result.is_success = False
    elif result.is_success and _request_expects_json_response(request_headers):
        rh = result.response_headers or {}
        ct = (rh.get("content-type") or rh.get("Content-Type") or "").lower()
        if ct and not _response_content_type_indicates_json(ct):
            info["api_contract"] = "expected_json_non_json_content_type"
            result.is_success = False
        elif isinstance(result.response, str) and result.response.lstrip().startswith(
            "<"
        ):
            info["api_contract"] = "expected_json_html_like_body"
            result.is_success = False
    result.additional_information = info


_LOG_REQUEST_BODY_MAX_LEN = 8000
_LOG_ERROR_RESPONSE_MAX_LEN = 2000


def _truncate_for_log(value: Any, max_len: int) -> Any:
    """Shorten large values before attaching to ``http_details`` (avoids huge JSON dumps)."""
    if value is None:
        return None
    if isinstance(value, bytes):
        text = value.decode("utf-8", errors="replace")
        return _truncate_for_log(text, max_len)
    if isinstance(value, str):
        if len(value) <= max_len:
            return value
        return value[:max_len] + f"... [truncated, total_chars={len(value)}]"
    if isinstance(value, dict | list):
        try:
            encoded = json.dumps(value, default=str)
        except TypeError:
            return f"<non-serializable {type(value).__name__}>"
        if len(encoded) <= max_len:
            return value
        return encoded[:max_len] + f"... [truncated, total_chars={len(encoded)}]"
    return value


def _log_method_for_entry(http_method: str) -> str:
    """Map request verb to cl ``LogEntry.method`` (HTTP verbs or COMMENT)."""
    m = (http_method or "").upper()
    if m in ("GET", "POST", "PUT", "DELETE", "PATCH"):
        return m
    return "COMMENT"


_SENSITIVE_HEADER_NAMES = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "x-domo-authentication",
        "x-domo-developer-token",
    }
)


def _headers_for_log(headers: dict, auth: "dmda.DomoAuth | None" = None) -> dict:
    """Copy of ``headers`` with auth and credential headers masked."""
    sensitive = set(_SENSITIVE_HEADER_NAMES)
    if auth is not None:
        sensitive.update(k.lower() for k in (getattr(auth, "auth_header", None) or {}))
    return {
        k: ("***" if k.lower() in sensitive else v) for k, v in (headers or {}).items()
    }


async def _log_debug_request(
    method: str,
    request_metadata: rgd.RequestMetadata,
    auth: "dmda.DomoAuth | None",
) -> None:
    """DEBUG record for an outgoing request (``debug_api``), credentials masked."""
    await logger.debug(
        f"debug_api request: {method} {request_metadata.url}",
        method=_log_method_for_entry(method),
        level_name="client",
        http_details={
            "method": method,
            "url": request_metadata.url,
            "headers": _headers_for_log(request_metadata.headers, auth),
            "params": request_metadata.params,
            "request_body": _truncate_for_log(
                request_metadata.body, _LOG_REQUEST_BODY_MAX_LEN
            ),
        },
    )


async def _log_debug_response(method: str, url: str, response: httpx.Response) -> None:
    """DEBUG record for a response (``debug_api``): status and size, never the body."""
    content_type = response.headers.get("content-type") or ""
    await logger.debug(
        f"debug_api response: HTTP {response.status_code} {content_type} "
        f"({len(response.content)} bytes) for {method} {url}",
        method=_log_method_for_entry(method),
        level_name="client",
    )


async def _log_get_data_unsuccessful(
    method: str,
    result: rgd.ResponseGetData,
    request_metadata: rgd.RequestMetadata,
) -> None:
    """Log ERROR when HTTP response is not successful (``http_details`` sanitized by cl).

    Logs at DEBUG instead when the status was declared with ``expected_statuses``.
    """
    log = logger.debug if is_expected_status(result.status) else logger.error
    await log(
        f"unable to get_data (HTTP {result.status})",
        method=_log_method_for_entry(method),
        level_name="client",
        http_details={
            "method": method,
            "url": request_metadata.url,
            "headers": _headers_for_log(request_metadata.headers),
            "params": request_metadata.params,
            "request_body": _truncate_for_log(
                request_metadata.body, _LOG_REQUEST_BODY_MAX_LEN
            ),
            "status_code": result.status,
            "response_body": _truncate_for_log(
                result.response, _LOG_ERROR_RESPONSE_MAX_LEN
            ),
        },
    )


async def _handle_domo_block_response(
    *,
    result: rgd.ResponseGetData,
    method: str,
    url: str,
    request_metadata: rgd.RequestMetadata,
    message: str,
    return_on_domo_block: bool,
) -> rgd.ResponseGetData:
    await _log_get_data_unsuccessful(method, result, request_metadata)
    if return_on_domo_block:
        return result
    raise GetDataError(message, url, response=result)


async def _log_transport_failure(
    method: str,
    request_metadata: rgd.RequestMetadata,
    exc: BaseException,
) -> None:
    """Log when no usable HTTP response exists (transport / httpx client errors)."""
    await logger.error(
        f"get_data transport error ({type(exc).__name__}): {exc}",
        method=_log_method_for_entry(method),
        level_name="client",
        http_details={
            "method": method,
            "url": request_metadata.url,
            "headers": _headers_for_log(request_metadata.headers),
            "params": request_metadata.params,
            "request_body": _truncate_for_log(
                request_metadata.body, _LOG_REQUEST_BODY_MAX_LEN
            ),
        },
    )


def create_headers(
    auth: "dmda.DomoAuth" = None,  # The authentication object containing the Domo API token.
    content_type: (
        str | None
    ) = None,  # The content type for the request. Defaults to None.
    headers: dict
    | None = None,  # Any additional headers for the request. Defaults to None.
) -> dict:  # The headers for the request.
    """
    Creates default headers for interacting with Domo APIs.
    """

    if headers is None:
        headers = {}

    headers = {
        "Content-Type": content_type or "application/json",
        "Connection": "keep-alive",
        "accept": "application/json, text/plain",
        **headers,
    }
    if auth:
        headers.update(**auth.auth_header)
    return headers


@asynccontextmanager
async def httpx_session_context(
    session: httpx.AsyncClient | None = None,
    is_verify: bool = False,
    cache_responses: bool = True,
    cache_config: dict | None = None,
):
    """Context manager for httpx session lifecycle with optional caching.

    Provides automatic session cleanup and supports HTTP response caching
    via CachedAsyncHTTPTransport. If a session is provided, it's reused
    and the caller manages its lifecycle. Otherwise, a new session is
    created and automatically closed when exiting the context.

    Args:
        session: Optional existing session to reuse (caller manages lifecycle)
        is_verify: SSL verification flag
        cache_responses: Enable HTTP response caching (default: True)
        cache_config: Optional cache configuration dict. Valid keys:
            - cache_size: Maximum number of cached responses
            - default_ttl: Default TTL in seconds for cached responses
            - invalidation_strategy: Strategy for cache invalidation
            - custom_invalidation_rules: Optional custom rules for CUSTOM strategy
            - collection_cache_size: Maximum number of cached collections
            - collection_cache_max_records: Maximum records per collection cache entry
            - ttl_config: Optional TTL configuration by URL pattern
            - collection_ttl_config: Optional collection TTL configuration

    Yields:
        httpx.AsyncClient session

    Example:
        Pass ``cache_responses=True`` for the default cache, ``cache_config={"cache_size": 2000,
        "default_ttl": 600}`` to tune it, or ``session=existing_session`` to reuse a client
        you own: ``async with httpx_session_context(...) as session``.
    """
    if session is not None:
        # Reuse provided session (caller manages lifecycle)
        yield session
    else:
        # Create new session with optional caching
        if cache_responses:
            from .cached_transport import CachedAsyncHTTPTransport

            # Filter cache_config to only include valid CachedAsyncHTTPTransport parameters
            valid_transport_params = {
                "cache_size",
                "default_ttl",
                "invalidation_strategy",
                "custom_invalidation_rules",
                "collection_cache_size",
                "collection_cache_max_records",
                "ttl_config",
                "collection_ttl_config",
            }

            filtered_config = (
                {k: v for k, v in cache_config.items() if k in valid_transport_params}
                if cache_config
                else {}
            )

            transport = CachedAsyncHTTPTransport(verify=is_verify, **filtered_config)
            session = httpx.AsyncClient(transport=transport)
        else:
            session = httpx.AsyncClient(verify=is_verify)

        try:
            yield session
        finally:
            await session.aclose()


@asynccontextmanager
async def managed_context(
    context: RouteContext | None = None,
    **context_kwargs,
):
    """Yield a [RouteContext][] with a session that is CLOSED on block exit.

    Opt-in utility for explicitly scoping a short-lived session that must not
    outlive the block — e.g. a one-off script that shouldn't leave a pooled
    session cached on ``auth``.

    NOTE: this is NOT the default reuse mechanism. Normal calls should just pass
    ``auth`` and rely on ``RouteContext.reuse_session`` (auth-level connection
    pooling, default on), which reuses one session across many calls and is the
    optimization for bulk operations. Use ``managed_context`` only when you want
    the session torn down deterministically instead of pooled on the auth.

    - If the incoming context already has an *open* session, it is reused and NOT
      closed (the caller owns its lifecycle).
    - Otherwise a session is created for the block and closed on exit.

    The incoming context is never mutated (``build_context`` copies it).
    """
    ctx = RouteContext.build_context(context=context, **context_kwargs)

    if ctx.session is not None and not getattr(ctx.session, "is_closed", False):
        yield ctx
        return

    async with httpx_session_context(
        cache_responses=ctx.cache_responses,
        is_verify=ctx.is_verify,
        cache_config=ctx.cache_config,
    ) as session:
        ctx.session = session
        yield ctx


def _create_httpx_session(
    session: httpx.AsyncClient | None,
    is_verify: bool = False,
    cache_responses: bool = False,
    cache_config: dict | None = None,
) -> tuple[httpx.AsyncClient, bool]:
    """Create or reuse an async HTTPX session and indicate if it should be closed."""
    is_close_session = False

    if session is None:
        is_close_session = True

        if cache_responses:
            from .cached_transport import CachedAsyncHTTPTransport

            valid_transport_params = {
                "cache_size",
                "default_ttl",
                "invalidation_strategy",
                "custom_invalidation_rules",
                "collection_cache_size",
                "collection_cache_max_records",
                "ttl_config",
                "collection_ttl_config",
            }

            filtered_config = (
                {k: v for k, v in cache_config.items() if k in valid_transport_params}
                if cache_config
                else {}
            )

            transport = CachedAsyncHTTPTransport(verify=is_verify, **filtered_config)
            session = httpx.AsyncClient(transport=transport)
        else:
            session = httpx.AsyncClient(verify=is_verify)
        # Tag the creating event loop so we can detect cross-loop reuse later.
        try:
            session._crew_event_loop = asyncio.get_running_loop()
        except RuntimeError:
            session._crew_event_loop = None

    return session, is_close_session


def _is_session_usable(session: httpx.AsyncClient | None) -> bool:
    """True if a pooled session is present, open, and bound to the current loop.

    A cached ``httpx.AsyncClient`` belongs to the event loop that created it;
    reusing it from a different loop (e.g. a second ``asyncio.run``) raises
    "Event loop is closed". This guards both the closed and cross-loop cases so
    the caller can transparently recreate the session.
    """
    if session is None or getattr(session, "is_closed", False):
        return False
    created_loop = getattr(session, "_crew_event_loop", None)
    if created_loop is not None:
        try:
            if (
                created_loop is not asyncio.get_running_loop()
                or created_loop.is_closed()
            ):
                return False
        except RuntimeError:
            return False
    return True


@dmce.run_with_retry()
@log_call(
    action_name="get_data",
    level_name="client",
    log_level="DEBUG",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
    color="light_blue",
)
async def get_data(  # noqa: C901
    url: str,
    method: str,
    auth: "dmda.DomoAuth" = None,
    content_type: str | None = None,
    headers: dict | None = None,
    body: dict | list | str | None = None,
    params: dict | None = None,
    context: RouteContext | None = None,
    debug_api: bool | None = None,
    session: httpx.AsyncClient | None = None,
    return_raw: bool | None = None,
    is_follow_redirects: bool | None = None,
    timeout_seconds: int | None = None,
    parent_class: str | None = None,
    debug_num_stacks_to_drop: int | None = None,
    is_verify: bool | None = None,
    dry_run: bool | None = None,
    return_on_domo_block: bool | None = None,
    **kwargs,
) -> rgd.ResponseGetData:
    """Asynchronously performs an HTTP request to retrieve data from a Domo API endpoint.

    Args:
        url: API endpoint URL
        method: HTTP method (GET, POST, PUT, DELETE, etc.)
        auth: Authentication object containing credentials
        content_type: Optional content type header
        headers: Additional HTTP headers
        body: Request body (dict, list, or string)
        params: Query parameters
        context: Optional RouteContext with debug/session settings (takes precedence over individual params)
        debug_api: Enable API debugging (overridden by context if provided)
        session: Optional httpx client session (overridden by context if provided)
        return_raw: Attach the ``httpx.Response`` on ``ResponseGetData.raw_response`` (does not suppress errors).
        is_follow_redirects: Follow HTTP redirects
        timeout_seconds: Request timeout in seconds
        parent_class: Optional parent class name for debugging (overridden by context if provided)
        debug_num_stacks_to_drop: Number of stack frames to drop in debug output (overridden by context if provided)
        is_verify: SSL verification flag
        dry_run: If True, return request parameters without executing
        return_on_domo_block: If True, return a ``ResponseGetData`` for VPN/allowlist HTML instead of raising
            ``GetDataError`` (still logged). Transport/httpx errors are always raised as ``TransportError``
            (chained from the original httpx error) after logging.

    Returns:
        ResponseGetData object containing the response
    """

    # Build context from individual parameters (manual params override context)
    context = RouteContext.build_context(
        context=context,
        session=session,
        debug_api=debug_api,
        debug_num_stacks_to_drop=debug_num_stacks_to_drop,
        parent_class=parent_class,
        is_follow_redirects=is_follow_redirects,
        is_verify=is_verify,
        dry_run=dry_run,
    )

    # Set defaults for params not in RouteContext
    timeout_seconds = timeout_seconds or DEFAULT_TIMEOUT
    return_raw = return_raw if return_raw is not None else False
    return_on_domo_block = (
        return_on_domo_block if return_on_domo_block is not None else False
    )

    if context.debug_api:
        await logger.debug(f"🐛 Debugging get_data: {method} {url}")

    # Create headers and session
    headers = create_headers(
        auth=auth, content_type=content_type, headers=headers or {}
    )

    # Reuse auth's pooled session when connection reuse is enabled. This
    # amortizes TCP/TLS handshakes across many calls (the bulk-operation win).
    # Independent of response caching (context.cache_responses).
    session_from_auth = None
    if (
        context.session is None
        and context.reuse_session
        and auth
        and hasattr(auth, "_cached_session")
        and _is_session_usable(auth._cached_session)
    ):
        session_from_auth = auth._cached_session

    # Create the session (with response-caching transport iff cache_responses).
    session, is_close_session = _create_httpx_session(
        session=session_from_auth or context.session,
        is_verify=context.is_verify,
        cache_responses=context.cache_responses,
        cache_config=context.cache_config,
    )

    # Cache a freshly-created session on auth for reuse. Don't close it — auth
    # owns its lifecycle (see auth.close_session()). Recreate if the previously
    # cached session is closed or bound to a dead/other event loop.
    if (
        context.reuse_session
        and auth
        and hasattr(auth, "_cached_session")
        and not _is_session_usable(auth._cached_session)
        and is_close_session  # Session was just created
    ):
        auth._cached_session = session
        context.session = session  # Update context to reference cached session
        is_close_session = False  # auth owns lifecycle; don't close here
    elif (
        context.reuse_session
        and auth
        and hasattr(auth, "_cached_session")
        and _is_session_usable(auth._cached_session)
        and context.session != auth._cached_session
    ):
        # auth has a usable cached session but context doesn't reference it
        context.session = auth._cached_session

    # Build metadata and additional information
    request_metadata = rgd.RequestMetadata(
        url=url, headers=headers, body=body, params=params
    )

    additional_information = {}
    if context.parent_class:
        additional_information["parent_class"] = context.parent_class

    if context.debug_api:
        await _log_debug_request(method, request_metadata, auth)

    # Handle dry run mode
    if context.dry_run:
        message = "[DEBUG] Dry run mode enabled. Request not sent."
        await logger.debug(message)

        additional_information["dry_run"] = True
        return rgd.ResponseGetData(
            status=200,
            response={
                "dry_run": True,
                "method": method,
                "url": url,
                "headers": headers,
                "body": body,
                "params": params,
                "auth": {
                    "domo_instance": auth.domo_instance if auth else None,
                    "auth_type": type(auth).__name__ if auth else None,
                },
            },
            is_success=True,
            request_metadata=request_metadata,
            additional_information=additional_information,
        )

    try:
        # Build and execute request
        request_kwargs = {
            "method": method,
            "url": url,
            "headers": headers,
            "params": params,
            "follow_redirects": context.is_follow_redirects,
            "timeout": timeout_seconds,
        }

        if isinstance(body, dict | list):
            request_kwargs["json"] = body
        elif isinstance(body, str):
            request_kwargs["content"] = body

        try:
            response = await session.request(**request_kwargs)
        except httpx.HTTPError as e:
            await _log_transport_failure(method, request_metadata, e)
            raise TransportError(
                message=f"{method} request transport failed",
                exception=e,
                domo_instance=auth.domo_instance if auth else None,
                additional_context={"url": url, "method": method},
            ) from e

        if context.debug_api:
            await _log_debug_response(method, url, response)

        # Domo VPN / allowlist HTML (skip when body is clearly JSON — see _body_may_contain_domo_html_block_page).
        domo_kind: str | None = None
        if _response_may_contain_domo_html_block_page(response):
            domo_kind = _detect_domo_block_kind(response.text, response.status_code)
        if domo_kind:
            result = rgd.ResponseGetData.from_httpx_response(
                res=response,
                request_metadata=request_metadata,
                additional_information=dict(additional_information),
                raw_response=response if return_raw else None,
            )
            _apply_expected_json_mismatch_failure(result, headers, domo_block=domo_kind)
            ip_address = rgd.find_ip(response.text)
            msg = (
                f"Blocked by VPN: {ip_address}"
                if domo_kind == "vpn"
                else f"Blocked by Allowlist: {ip_address}"
            )
            return await _handle_domo_block_response(
                result=result,
                method=method,
                url=url,
                request_metadata=request_metadata,
                message=msg,
                return_on_domo_block=return_on_domo_block,
            )

        if return_raw:
            result = rgd.ResponseGetData.from_httpx_response(
                res=response,
                request_metadata=request_metadata,
                additional_information=additional_information,
                raw_response=response,
            )
        else:
            result = rgd.ResponseGetData.from_httpx_response(
                res=response,
                request_metadata=request_metadata,
                additional_information=additional_information,
            )

        _apply_expected_json_mismatch_failure(result, headers, domo_block=None)

        if not result.is_success:
            await _log_get_data_unsuccessful(method, result, request_metadata)

        return result

    finally:
        if is_close_session:
            await session.aclose()


@dmce.run_with_retry()
@log_call(
    action_name="get_data_stream",
    level_name="client",
    log_level="DEBUG",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_data_stream(  # noqa: C901
    url: str,
    auth: dmda.DomoAuth,
    method: str = "GET",
    content_type: str | None = "application/json",
    headers: dict | None = None,
    params: dict | None = None,
    context: RouteContext | None = None,
    debug_api: bool | None = None,
    timeout_seconds: int = DEFAULT_STREAM_TIMEOUT,
    parent_class: str | None = None,
    session: httpx.AsyncClient | None = None,
    is_verify: bool | None = None,
    is_follow_redirects: bool | None = None,
    return_on_domo_block: bool | None = None,
) -> rgd.ResponseGetData:
    """Asynchronously streams data from a Domo API endpoint.

    Args:
        url: API endpoint URL.
        auth: Authentication object for Domo APIs.
        method: HTTP method to use, default is GET.
        content_type: Optional content type header.
        headers: Additional HTTP headers.
        params: Query parameters for the request.
        context: Optional RouteContext with debug/session settings (takes precedence over individual params)
        debug_api: Enable debugging information (overridden by context if provided).
        timeout_seconds: Maximum time to wait for a response (in seconds).
        parent_class: (Optional) Name of the calling class (overridden by context if provided).
        session: Optional HTTPX session to be used (overridden by context if provided).
        is_verify: SSL verification flag.
        is_follow_redirects: Follow HTTP redirects if True.
        return_on_domo_block: If True, return ``ResponseGetData`` for VPN/allowlist HTML instead of raising
            ``GetDataError``. Transport/httpx errors are logged and re-raised unchanged.

    Returns:
        An instance of ResponseGetData containing the streamed response data.
    """
    # Build context from individual parameters (same pattern as get_data)
    context = RouteContext.build_context(
        context=context,
        session=session,
        debug_api=debug_api,
        parent_class=parent_class,
        is_verify=is_verify,
        is_follow_redirects=is_follow_redirects,
    )

    if context.debug_api:
        message = f"[DEBUG] get_data_stream: {method} {url}"
        await logger.debug(message)

    if auth and not auth.token:
        await auth.get_auth_token()

    headers = headers or {}
    headers.update({"Connection": "keep-alive"})
    headers = create_headers(headers=headers, content_type=content_type, auth=auth)

    # Create request metadata
    request_metadata = rgd.RequestMetadata(
        url=url,
        headers=headers,
        body=None,
        params=params,
    )

    # Create additional information with parent_class
    additional_information = {}
    if context.parent_class:
        additional_information["parent_class"] = context.parent_class

    if context.debug_api:
        await _log_debug_request(method, request_metadata, auth)

    session, is_close_session = _create_httpx_session(
        session=context.session,
        is_verify=context.is_verify,
    )

    return_on_domo_block = (
        return_on_domo_block if return_on_domo_block is not None else False
    )

    try:
        try:
            async with session.stream(
                method,
                url=url,
                headers=headers,
                follow_redirects=context.is_follow_redirects,
                timeout=timeout_seconds,
            ) as res:
                resp_headers = dict(res.headers) if res.headers else {}
                elapsed = None
                try:
                    if hasattr(res, "elapsed") and res.elapsed:
                        elapsed = res.elapsed.total_seconds()
                except RuntimeError:
                    elapsed = None

                if res.status_code != 200:
                    response_text = (
                        res.text if hasattr(res, "text") else str(await res.aread())
                    )
                    domo_kind = None
                    if _body_may_contain_domo_html_block_page(
                        resp_headers.get("content-type") or "", response_text
                    ):
                        domo_kind = _detect_domo_block_kind(
                            response_text, res.status_code
                        )
                    if domo_kind:
                        result = rgd.ResponseGetData(
                            status=res.status_code,
                            response=response_text,
                            is_success=True,
                            request_metadata=request_metadata,
                            additional_information=dict(additional_information),
                            response_headers=resp_headers,
                            elapsed=elapsed,
                        )
                        _apply_expected_json_mismatch_failure(
                            result, headers, domo_block=domo_kind
                        )
                        ip_address = rgd.find_ip(response_text)
                        msg = (
                            f"Blocked by VPN: {ip_address}"
                            if domo_kind == "vpn"
                            else f"Blocked by Allowlist: {ip_address}"
                        )
                        return await _handle_domo_block_response(
                            result=result,
                            method=method,
                            url=url,
                            request_metadata=request_metadata,
                            message=msg,
                            return_on_domo_block=return_on_domo_block,
                        )
                    res_obj = rgd.ResponseGetData(
                        status=res.status_code,
                        response=response_text,
                        is_success=False,
                        request_metadata=request_metadata,
                        additional_information=dict(additional_information),
                        response_headers=resp_headers,
                        elapsed=elapsed,
                    )
                    _apply_expected_json_mismatch_failure(res_obj, headers)
                    await _log_get_data_unsuccessful(method, res_obj, request_metadata)
                    return res_obj

                resp_ct = resp_headers.get("content-type") or ""
                expect_json = _request_expects_json_response(headers)
                if expect_json and not _response_content_type_indicates_json(resp_ct):
                    peek = bytearray()
                    async for chunk in res.aiter_bytes():
                        peek.extend(chunk)
                        if len(peek) >= STREAM_BODY_PEEK_MAX:
                            break
                    text_peek = bytes(peek).decode("utf-8", errors="replace")
                    domo_kind = None
                    if _body_may_contain_domo_html_block_page(resp_ct, text_peek):
                        domo_kind = _detect_domo_block_kind(text_peek, res.status_code)
                    async for _chunk in res.aiter_bytes():
                        pass
                    if domo_kind:
                        result = rgd.ResponseGetData(
                            status=200,
                            response=text_peek,
                            is_success=True,
                            request_metadata=request_metadata,
                            additional_information=dict(additional_information),
                            response_headers=resp_headers,
                            elapsed=elapsed,
                        )
                        _apply_expected_json_mismatch_failure(
                            result, headers, domo_block=domo_kind
                        )
                        ip_address = rgd.find_ip(text_peek)
                        msg = (
                            f"Blocked by VPN: {ip_address}"
                            if domo_kind == "vpn"
                            else f"Blocked by Allowlist: {ip_address}"
                        )
                        return await _handle_domo_block_response(
                            result=result,
                            method=method,
                            url=url,
                            request_metadata=request_metadata,
                            message=msg,
                            return_on_domo_block=return_on_domo_block,
                        )
                    res_obj = rgd.ResponseGetData(
                        status=200,
                        response=text_peek,
                        is_success=False,
                        request_metadata=request_metadata,
                        additional_information={
                            **additional_information,
                            "api_contract": "expected_json_non_json_stream",
                        },
                        response_headers=resp_headers,
                        elapsed=elapsed,
                    )
                    _apply_expected_json_mismatch_failure(res_obj, headers)
                    await _log_get_data_unsuccessful(method, res_obj, request_metadata)
                    return res_obj

                content = bytearray()
                async for chunk in res.aiter_bytes():
                    content += chunk

                res_obj = rgd.ResponseGetData(
                    status=res.status_code,
                    response=bytes(content),
                    is_success=True,
                    request_metadata=request_metadata,
                    additional_information=additional_information,
                    response_headers=resp_headers,
                    elapsed=elapsed,
                )
                _apply_expected_json_mismatch_failure(res_obj, headers)
                if not res_obj.is_success:
                    await _log_get_data_unsuccessful(method, res_obj, request_metadata)
                return res_obj
        except httpx.HTTPError as e:
            await _log_transport_failure(method, request_metadata, e)
            raise TransportError(
                message=f"{method} stream transport failed",
                exception=e,
                domo_instance=auth.domo_instance if auth else None,
                additional_context={"url": url, "method": method},
            ) from e

    finally:
        if is_close_session:
            await session.aclose()


class LooperError(DomoError):
    def __init__(self, loop_stage: str, message):
        super().__init__(message=f"{loop_stage} - {message}")


@log_call(action_name="looper", level_name="client", log_level="DEBUG")
async def looper(  # noqa: C901
    auth: dmda.DomoAuth,
    session: httpx.AsyncClient | None = None,
    url: str | None = None,
    offset_params: dict | None = None,
    arr_fn: Callable | None = None,
    loop_until_end: bool = False,  # usually you'll set this to true.  it will override maximum
    method="POST",
    body: dict | None = None,
    fixed_params: dict | None = None,
    offset_params_in_body: bool = False,
    body_fn=None,
    limit=1000,
    skip=0,
    maximum=0,
    context: RouteContext | None = None,
    debug_api: bool = False,
    debug_loop: bool = False,
    debug_num_stacks_to_drop: int = 1,
    parent_class: str | None = None,
    timeout_seconds: int = 10,
    wait_sleep: int = 0,
    is_verify: bool = False,
    return_raw: bool = False,
    return_on_domo_block: bool = False,
    # NEW: Collection cache parameters
    use_collection_cache: bool = True,
    collection_cache_ttl: int | None = None,
    invalidate_collection_cache: bool = False,
) -> rgd.ResponseGetData:
    """Iteratively retrieves paginated data from a Domo API endpoint with optional collection caching.

    Args:
        auth: Authentication object for Domo APIs.
        session: HTTPX AsyncClient session used for making requests (overridden by context if provided).
        url: API endpoint URL for data retrieval.
        offset_params: Dictionary specifying the pagination keys (e.g., 'offset', 'limit').
        arr_fn: Function to extract records from the API response.
        loop_until_end: If True, continues fetching until no new records are returned.
        method: HTTP method to use (default is POST).
        body: Request payload (if required).
        fixed_params: Fixed query parameters to include in every request.
        offset_params_in_body: Whether to include pagination parameters inside the request body.
        body_fn: Function to modify the request body before each request.
        limit: Number of records to retrieve per request.
        skip: Initial offset value.
        maximum: Maximum number of records to retrieve.
        context: Optional RouteContext with debug/session settings (takes precedence over individual params)
        debug_api: Enable debugging output for API calls.
        debug_loop: Enable debugging output for the looping process.
        debug_num_stacks_to_drop: Number of stack frames to drop in traceback for debugging (overridden by context if provided).
        parent_class: (Optional) Name of the calling class (overridden by context if provided).
        timeout_seconds: Request timeout value.
        wait_sleep: Time to wait between consecutive requests (in seconds).
        is_verify: SSL verification flag.
        return_raw: Flag to return the raw response instead of processed data.
        return_on_domo_block: Forwarded to ``get_data`` — return ``ResponseGetData`` on VPN/allowlist HTML
            instead of raising ``GetDataError`` on the first failed page.
        use_collection_cache: Enable collection-level caching (caches complete paginated results).
        collection_cache_ttl: TTL in seconds for collection cache (None = use transport default).
        invalidate_collection_cache: Force invalidation of collection cache before fetching.

    Returns:
        An instance of ResponseGetData containing the aggregated data and pagination metadata.
    """
    # Extract parameters from context if provided (manual params take precedence)
    if isinstance(context, RouteContext):
        session = session or context.session
        debug_num_stacks_to_drop = (
            context.debug_num_stacks_to_drop
            if context.debug_num_stacks_to_drop is not None
            else debug_num_stacks_to_drop
        )
        parent_class = context.parent_class or parent_class
        # Only use context.debug_api if manual param is False (default)
        debug_api = debug_api or (context.debug_api if context.debug_api else False)

    is_close_session = False

    session, is_close_session = _create_httpx_session(session, is_verify=is_verify)

    # Phase 2: Collection Cache Check
    if use_collection_cache and hasattr(session, "_transport"):
        transport = session._transport

        if hasattr(transport, "get_collection_cache"):
            auth_instance = auth.domo_instance

            # Manual invalidation if requested
            if invalidate_collection_cache:  # noqa: SIM102
                if hasattr(transport, "invalidate_collection_by_url"):
                    await transport.invalidate_collection_by_url(url)
                    if debug_loop:
                        await logger.debug(f"Collection cache invalidated for {url}")

            # Try collection cache
            cached = await transport.get_collection_cache(
                base_url=url,
                params=fixed_params or {},
                auth_instance=auth_instance,
            )

            if cached:
                if debug_loop:
                    await logger.info(
                        f"Collection cache hit: {cached.total_records} records, "
                        f"cached_at={cached.cached_at.isoformat()}, "
                        f"saved {cached.request_count} API calls"
                    )

                # Return cached data
                return rgd.ResponseGetData(
                    status=200,
                    response=cached.data,
                    is_success=True,
                    additional_information={
                        "cache_hit": True,
                        "from_collection_cache": True,
                        "cached_at": cached.cached_at.isoformat(),
                        "total_records": cached.total_records,
                        "original_request_count": cached.request_count,
                    },
                )

    all_rows = []
    is_loop = True
    request_count = 0  # Track number of API calls made

    res: rgd.ResponseGetData | None = None

    if maximum and maximum <= limit and not loop_until_end:
        limit = maximum

    while is_loop:
        params = fixed_params or {}

        if offset_params_in_body:
            if body is None:
                body = {}
            body.update(
                {offset_params.get("offset"): skip, offset_params.get("limit"): limit}
            )

        else:
            params.update(
                {offset_params.get("offset"): skip, offset_params.get("limit"): limit}
            )

        if body_fn:
            body = body_fn(skip, limit, body)

        if debug_loop:
            await logger.debug(
                f"\n🚀 Retrieving records {skip} through {skip + limit} via {url}"
            )

            message = {
                "action": "looper_request",
                "params": params,
                "body": body,
                "skip": skip,
                "limit": limit,
            }

        res = await get_data(
            auth=auth,
            url=url,
            method=method,
            params=params,
            body=body,
            timeout_seconds=timeout_seconds,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            session=session,
            context=context,
            return_raw=return_raw,
            return_on_domo_block=return_on_domo_block,
        )
        request_count += 1  # Track number of API calls

        if not res or not res.is_success:
            if is_close_session:
                await session.aclose()

            fallback_metadata = rgd.RequestMetadata(
                url=url or "",
                headers={},
                body=None,
                params=params or fixed_params or {},
            )
            fallback_info = {}
            if parent_class:
                fallback_info["parent_class"] = parent_class
            return res or rgd.ResponseGetData(
                status=500,
                response="No response",
                is_success=False,
                request_metadata=fallback_metadata,
                additional_information=fallback_info,
            )

        if return_raw:
            return res

        new_records = arr_fn(res)

        all_rows += new_records

        if len(new_records) == 0:
            is_loop = False

        if maximum and len(all_rows) >= maximum and not loop_until_end:
            is_loop = False

        message = f"🐛 Looper iteration complete: {{'all_rows': {len(all_rows)}, 'new_records': {len(new_records)}, 'skip': {skip}, 'limit': {limit}}}"

        if debug_loop:
            await logger.debug(message)

        if maximum and skip + limit > maximum and not loop_until_end:
            limit = maximum - len(all_rows)

        skip += len(new_records)
        await asyncio.sleep(wait_sleep)

    if debug_loop:
        message = f"\n🎉 Success - {len(all_rows)} records retrieved from {url} in query looper (made {request_count} API calls)\n"
        await logger.info(message)

    # Phase 2: Store Collection Cache
    if (
        use_collection_cache
        and hasattr(session, "_transport")
        and all_rows
        and request_count > 0
    ):
        transport = session._transport

        if hasattr(transport, "store_collection_cache"):
            auth_instance = auth.domo_instance

            await transport.store_collection_cache(
                base_url=url,
                params=fixed_params or {},
                auth_instance=auth_instance,
                data=all_rows,
                request_count=request_count,
                ttl=collection_cache_ttl,
            )

            if debug_loop:
                await logger.info(
                    f"Collection cached: {len(all_rows)} records, {request_count} requests"
                )

    if is_close_session:
        await session.aclose()

    if not res:
        fallback_metadata = rgd.RequestMetadata(
            url=url or "",
            headers={},
            body=None,
            params=fixed_params or {},
        )
        fallback_info = {}
        if parent_class:
            fallback_info["parent_class"] = parent_class
        return rgd.ResponseGetData(
            status=500,
            response="No response received",
            is_success=False,
            request_metadata=fallback_metadata,
            additional_information=fallback_info,
        )

    return rgd.ResponseGetData.from_looper(res=res, array=all_rows)


class RouteFunctionResponseTypeError(TypeError):
    def __init__(self, result):
        super().__init__(
            f"Expected function to return an instance of ResponseGetData got {type(result)} instead.  Refactor function to return ResponseGetData class"
        )


def route_function(func: Callable[..., Any]) -> Callable[..., Any]:  # noqa: C901
    """
    Decorator for route functions to ensure they receive a built RouteContext.

    This decorator automatically builds a RouteContext from individual parameters
    or a pre-built context, eliminating the need for route functions to manually
    call RouteContext.build_context().

    ⚠️ IMPORTANT: Route functions decorated with @route_function MUST NOT call
    RouteContext.build_context() inside their function body. The decorator handles
    context building automatically. Route functions should only accept
    `context: RouteContext | None = None` as a parameter and pass it through to
    get_data/looper.

    Args:
        func (Callable[..., Any]): The function to decorate.

    Returns:
        Callable[..., Any]: The decorated function.

    The decorated function takes the following arguments:
        *args (Any): Positional arguments for the decorated function.
        parent_class (str, optional): The parent class. Defaults to None.
        debug_num_stacks_to_drop (int, optional): The number of stacks to drop for debugging. Defaults to 1.
        debug_api (bool, optional): Whether to debug the API. Defaults to False.
        session (httpx.AsyncClient, optional): The HTTPX client session. Defaults to None.
        log_level (LogLevel | str, optional): The log level. Defaults to LogLevel.INFO.
        dry_run (bool, optional): If True, return request parameters without executing. Defaults to False.
        context (RouteContext, optional): A pre-built route context object. Defaults to None.
        **kwargs (Any): Additional keyword arguments for the decorated function.
    """
    import inspect

    # Check if the function accepts 'context' parameter
    sig = inspect.signature(func)
    is_accepts_context = "context" in sig.parameters or any(
        param.kind == inspect.Parameter.VAR_KEYWORD for param in sig.parameters.values()
    )

    @wraps(func)
    async def wrapper(  # noqa: C901
        *args: Any,
        parent_class: str | None = None,
        debug_num_stacks_to_drop: int = 1,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        log_level: str | None = None,
        dry_run: bool = False,
        context: RouteContext | None = None,
        **kwargs: Any,
    ) -> Any:
        # Build context from parameters using RouteContext.build_context()
        # Only pass parameters that are not None to avoid overwriting with defaults
        context_params = {}
        if session is not None:
            context_params["session"] = session
        if debug_api is not False:  # Only pass if explicitly True
            context_params["debug_api"] = debug_api
        if debug_num_stacks_to_drop != 1:  # Only pass if not default
            context_params["debug_num_stacks_to_drop"] = debug_num_stacks_to_drop
        if parent_class is not None:
            context_params["parent_class"] = parent_class
        if log_level is not None:
            context_params["log_level"] = log_level
        if dry_run is not False:  # Only pass if explicitly True
            context_params["dry_run"] = dry_run

        context = RouteContext.build_context(context, **context_params)

        # Build kwargs for the function call
        call_kwargs = {**kwargs}

        # Only pass context if the function accepts it
        if is_accepts_context:
            call_kwargs["context"] = context
        else:
            # Pass individual parameters if function doesn't accept context
            if "debug_api" in sig.parameters:
                call_kwargs["debug_api"] = debug_api
            if "session" in sig.parameters:
                call_kwargs["session"] = session
            if "parent_class" in sig.parameters:
                call_kwargs["parent_class"] = parent_class
            if "debug_num_stacks_to_drop" in sig.parameters:
                call_kwargs["debug_num_stacks_to_drop"] = debug_num_stacks_to_drop
            if "dry_run" in sig.parameters:
                call_kwargs["dry_run"] = dry_run

        result = await func(*args, **call_kwargs)

        if not isinstance(result, rgd.ResponseGetData):
            raise RouteFunctionResponseTypeError(result)

        return result

    return wrapper
