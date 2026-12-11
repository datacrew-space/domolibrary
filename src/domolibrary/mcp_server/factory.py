"""Turn domolibrary callables into FastMCP v3 tools via a single generic factory.

A domolibrary entry point is shaped `(auth, <domain params>, *, <plumbing>, **context_kwargs)`.
`build_tool_fn` synthesizes an async wrapper whose public signature is
`(instance: str, <domain params>, ctx)` — plumbing stripped — that resolves the
named instance to a `DomoAuth`, invokes the target, and serializes the result.
"""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable
from typing import Any

from fastmcp import Context
from fastmcp.tools import Tool

from ..client.context import RouteContext
from ..utils.logging.colored_logger import get_colored_logger
from .context_logger import MCPContextLogger
from .serialize import to_mcp_json

logger = get_colored_logger()

# domolibrary plumbing params that must never become MCP tool inputs. `ctx` is the
# FastMCP Context — stripped from the public schema and injected into targets
# (e.g. progress-reporting workflows) that explicitly declare it.
PLUMBING_PARAMS = frozenset(
    {
        "auth",
        "cls",
        "self",
        "return_raw",
        "debug_api",
        "debug_num_stacks_to_drop",
        "session",
        "context",
        "ctx",
    }
)

# (instance, bearer_token | None) -> DomoAuth
AuthResolver = Callable[[str, str | None], Awaitable[Any]]


def _extract_bearer_token(ctx: Any) -> str | None:
    """Best-effort extraction of the caller's bearer token from the FastMCP ctx.

    The exact header-access path should be confirmed against the installed
    FastMCP version at deploy time; on any mismatch this degrades to None.
    """
    if ctx is None:
        return None
    try:
        headers = ctx.request_context.request.headers
        auth = headers.get("authorization") or headers.get("Authorization")
    except AttributeError as e:
        # No HTTP request on this context (for example the stdio transport).
        logger.debug_sync(f"no bearer token on the MCP context: {e}")
        return None
    if auth and auth.lower().startswith("bearer "):
        return auth[len("bearer ") :]
    return auth


def _domain_parameters(target: Callable) -> list[inspect.Parameter]:
    """Domain params of `target` with plumbing and var-args removed."""
    params = []
    for name, param in inspect.signature(target).parameters.items():
        if name in PLUMBING_PARAMS:
            continue
        if param.kind in (
            inspect.Parameter.VAR_KEYWORD,
            inspect.Parameter.VAR_POSITIONAL,
        ):
            continue
        params.append(param)
    return params


def build_tool_fn(
    target: Callable[..., Awaitable[Any]],
    auth_resolver: AuthResolver,
    *,
    name: str | None = None,
) -> Callable[..., Awaitable[Any]]:
    """Build an async MCP tool wrapper around a domolibrary callable."""
    domain = _domain_parameters(target)
    accepts_ctx = "ctx" in inspect.signature(target).parameters

    async def wrapper(instance: str, ctx: Context | None = None, **domain_kwargs):
        verbose = bool(domain_kwargs.pop("verbose", False))
        auth = await auth_resolver(instance, _extract_bearer_token(ctx))
        # Logger rides on the context (build_context preserves it). debug_api /
        # log_level are passed as kwargs so they propagate through each method's
        # build_context instead of being reset by per-method defaults.
        route_context = RouteContext(
            logger=MCPContextLogger(ctx) if ctx is not None else None,
        )
        if verbose:
            domain_kwargs["debug_api"] = True
            domain_kwargs["log_level"] = "DEBUG"
        if accepts_ctx:
            domain_kwargs["ctx"] = ctx
        result = await target(auth=auth, context=route_context, **domain_kwargs)
        return to_mcp_json(result)

    # Synthesize the public signature: instance, <domain params>, ctx.
    # Required params (no default) precede defaulted params to stay valid.
    required = [p for p in domain if p.default is inspect.Parameter.empty]
    defaulted = [p for p in domain if p.default is not inspect.Parameter.empty]
    new_params = [
        inspect.Parameter(
            "instance", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=str
        ),
        *[p.replace(kind=inspect.Parameter.POSITIONAL_OR_KEYWORD) for p in required],
        *[p.replace(kind=inspect.Parameter.POSITIONAL_OR_KEYWORD) for p in defaulted],
        inspect.Parameter(
            "verbose",
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            annotation=bool,
            default=False,
        ),
        inspect.Parameter(
            "ctx",
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            annotation=Context | None,
            default=None,
        ),
    ]
    wrapper.__signature__ = inspect.Signature(new_params)
    # FastMCP/pydantic build the schema from get_type_hints (i.e. __annotations__),
    # so keep annotations in sync with the synthesized signature.
    wrapper.__annotations__ = {
        p.name: (p.annotation if p.annotation is not inspect.Parameter.empty else Any)
        for p in new_params
    }
    wrapper.__name__ = name or getattr(target, "__name__", "tool")
    wrapper.__doc__ = inspect.getdoc(target)
    return wrapper


def make_tool(
    target: Callable[..., Awaitable[Any]],
    auth_resolver: AuthResolver,
    *,
    name: str | None = None,
    tags: set[str] | None = None,
    annotations: Any | None = None,
) -> Tool:
    """Build and register a FastMCP tool from a domolibrary callable."""
    fn = build_tool_fn(target, auth_resolver, name=name)
    return Tool.from_function(fn, name=fn.__name__, tags=tags, annotations=annotations)
