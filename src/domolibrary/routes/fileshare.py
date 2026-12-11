from __future__ import annotations

from typing import Any

from ..auth.base import DomoAuth
from ..base.exceptions import RouteError
from ..client import (
    get_data as gd,
)
from ..client import (
    response as rgd,
)
from ..client.context import RouteContext
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor

__all__ = [
    "FileShare_CRUD_Error",
    "FileShare_GET_Error",
    "add_share_permissions",
    "create_share",
    "delete_share",
    "get_share_permissions",
    "get_shares",
    "update_share",
]


class FileShare_GET_Error(RouteError):
    """Raised when fileshare retrieval operations fail."""

    def __init__(
        self,
        share_id: str | None = None,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or "FileShare retrieval failed",
            entity_id=share_id,
            res=res,
            **kwargs,
        )


class FileShare_CRUD_Error(RouteError):
    """Raised when fileshare create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str,
        share_id: str | None = None,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or f"FileShare {operation} operation failed",
            entity_id=share_id,
            res=res,
            **kwargs,
        )


# ---------------------------------------------------------------------------
# GET /fileshare/v1/shares  (issue #40)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_shares(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Return all fileshares visible to the authenticated user."""

    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/fileshare/v1/shares"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise FileShare_GET_Error(res=res)

    return res


# ---------------------------------------------------------------------------
# GET /fileshare/v1/shares/{id}/permissions  (issue #41)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_share_permissions(
    share_id: str,
    auth: DomoAuth | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Return the permission list for a fileshare."""

    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/fileshare/v1/shares/{share_id}/permissions"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise FileShare_GET_Error(share_id=share_id, res=res)

    return res


# ---------------------------------------------------------------------------
# POST /fileshare/v1/shares  (issue #42)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_share(
    auth: DomoAuth,
    body: dict[str, Any],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a new fileshare."""

    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/fileshare/v1/shares"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise FileShare_CRUD_Error(operation="create", res=res)

    return res


# ---------------------------------------------------------------------------
# POST /fileshare/v1/shares/{id}/permissions  (issue #43)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def add_share_permissions(
    share_id: str,
    auth: DomoAuth | None = None,
    body: dict[str, Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Add permissions to an existing fileshare."""

    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/fileshare/v1/shares/{share_id}/permissions"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )

    if not res.is_success:
        raise FileShare_CRUD_Error(
            operation="add permissions", share_id=share_id, res=res
        )

    return res


# ---------------------------------------------------------------------------
# PUT /fileshare/v1/shares/{id}  (issue #44)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_share(
    share_id: str,
    auth: DomoAuth | None = None,
    body: dict[str, Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Update an existing fileshare."""

    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/fileshare/v1/shares/{share_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )

    if not res.is_success:
        raise FileShare_CRUD_Error(operation="update", share_id=share_id, res=res)

    return res


# ---------------------------------------------------------------------------
# DELETE /fileshare/v1/shares/{id}  (issue #39)
# ---------------------------------------------------------------------------


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_share(
    share_id: str,
    auth: DomoAuth | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Delete a fileshare by ID."""

    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/fileshare/v1/shares/{share_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )

    if not res.is_success:
        raise FileShare_CRUD_Error(operation="delete", share_id=share_id, res=res)

    return res
