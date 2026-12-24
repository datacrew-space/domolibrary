"""Magic ETL tile documentation route operations."""

from __future__ import annotations

from ...auth.base import DomoAuth
from ...client import (
    get_data as gd,
)
from ...client import (
    response as rgd,
)
from ...client.context import RouteContext
from ...utils.logging.colored_logger import LogDecoratorConfig, log_call
from ...utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .exceptions import MagicETLTileDocumentation_GET_Error

__all__ = [
    "get_magic_etl_tile_documentation",
    "get_magic_etl_tile_documentation_v1",
]


# Preferred: always use current (v2) endpoint, fallback to v1 if unavailable
@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_magic_etl_tile_documentation(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Retrieve tile/function documentation for Magic ETL from the Domo API (v2 preferred).

    Args:
        auth: Authentication object
        context: RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData containing the Magic ETL tile documentation

    Raises:
        MagicETLTileDocumentation_GET_Error: If the request fails
    """
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v2/expression-docs"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise MagicETLTileDocumentation_GET_Error(res=res)

    return res


# Explicit v1 endpoint for fallback
@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_magic_etl_tile_documentation_v1(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Retrieve tile/function documentation for Magic ETL from the Domo API (v1 fallback).

    Args:
        auth: Authentication object
        context: RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData containing the Magic ETL tile documentation

    Raises:
        MagicETLTileDocumentation_GET_Error: If the request fails
    """
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/expression-docs"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise MagicETLTileDocumentation_GET_Error(res=res)

    return res
