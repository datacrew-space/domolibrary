"""
BeastMode Route Functions

This module provides functions for managing Domo BeastModes (calculated fields)
including search, retrieval, locking operations, and finding BeastModes associated
with cards, datasets, and pages.

Functions:
    search_beastmodes: Search for BeastModes with filters
    lock_beastmode: Lock or unlock a BeastMode
    get_beastmode_by_id: Retrieve a specific BeastMode by ID
    get_card_beastmodes: Get BeastModes associated with a card
    get_dataset_beastmodes: Get BeastModes associated with a dataset
    get_page_beastmodes: Get BeastModes associated with a page
    generate_beastmode_body: Utility function for building search request body

Exception Classes:
    BeastMode_GET_Error: Raised when BeastMode retrieval fails
    BeastMode_CRUD_Error: Raised when BeastMode create/update/delete operations fail
    SearchBeastModeNotFoundError: Raised when BeastMode search returns no results
"""

from __future__ import annotations

import re
from enum import Enum

from ..auth.base import DomoAuth
from ..base.base import DomoEnumMixin
from ..base.exceptions import RouteError
from ..client import (
    get_data as gd,
)
from ..client import (
    response as rgd,
)
from ..client.context import RouteContext
from ..utils import chunk_execution as dmce
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .page import core as page_routes_core

# Backticked column tokens in a Beast Mode expression, e.g. `Amount`.
_BACKTICK_COLUMN = re.compile(r"`[^`]+`")

__all__ = [
    "BeastMode_CRUD_Error",
    "BeastMode_GET_Error",
    "BeastMode_Locked_Error",
    "SearchBeastModeNotFoundError",
    "Search_BeastModeLink",
    "create_beastmode",
    "delete_beastmode",
    "generate_beastmode_body",
    "get_beastmode_by_id",
    "get_card_beastmodes",
    "get_dataset_beastmodes",
    "get_page_beastmodes",
    "lock_beastmode",
    "search_beastmodes",
    "search_variables",
    "update_beastmode",
]


class BeastMode_GET_Error(RouteError):
    """
    Raised when BeastMode retrieval operations fail.

    This exception is used for failures during GET operations on BeastModes,
    including API errors and unexpected response formats.
    """

    def __init__(
        self,
        entity_id: str | None = None,
        res: rgd.ResponseGetData | None = None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            if entity_id:
                message = f"Failed to retrieve BeastMode {entity_id}"
            else:
                message = "Failed to retrieve BeastModes"

        super().__init__(message=message, entity_id=entity_id, res=res, **kwargs)


class BeastMode_CRUD_Error(RouteError):
    """
    Raised when BeastMode create, update, or delete operations fail.

    This exception is used for failures during lock/unlock operations
    or other modification operations on BeastModes.
    """

    def __init__(
        self,
        operation: str,
        entity_id: str | None = None,
        res: rgd.ResponseGetData | None = None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            if entity_id:
                message = f"BeastMode {operation} failed for BeastMode {entity_id}"
            else:
                message = f"BeastMode {operation} operation failed"

        super().__init__(
            message=message,
            entity_id=entity_id,
            res=res,
            additional_context={"operation": operation},
            **kwargs,
        )


class BeastMode_Locked_Error(BeastMode_CRUD_Error):
    """
    Raised when a modification is attempted on a locked BeastMode.

    Unlock the BeastMode first (``DomoBeastMode.unlock()``) before updating it.
    """

    def __init__(self, operation: str, entity_id: str | None = None, **kwargs):
        super().__init__(
            operation=operation,
            entity_id=entity_id,
            message=(f"BeastMode {entity_id} is locked; unlock it before {operation}"),
            **kwargs,
        )


class SearchBeastModeNotFoundError(RouteError):
    """
    Raised when BeastMode search operations return no results.

    This exception is used when searching for specific BeastModes that
    don't exist or when search criteria match no BeastModes.
    """

    def __init__(
        self,
        search_criteria: str,
        res: rgd.ResponseGetData | None = None,
        **kwargs,
    ):
        message = f"No BeastModes found matching: {search_criteria}"
        super().__init__(
            message=message,
            res=res,
            additional_context={"search_criteria": search_criteria},
            **kwargs,
        )


class Search_BeastModeLink(DomoEnumMixin, Enum):
    CARD = "CARD"
    DATASOURCE = "DATA_SOURCE"


def generate_beastmode_body(
    name: str | None = None,
    filters: list[dict] | None = None,
    is_unlocked: bool | None = None,
    is_not_variable: bool | None = True,
    link: Search_BeastModeLink = None,
):
    """Build the POST body for ``/query/v1/functions/search``.

    The Functions API backs both beast modes and variables. The ``is_not_variable``
    flag selects which:

    - ``True`` (default): exclude variables — beast modes only (adds ``notvariable``).
    - ``False``: only variables (adds ``variable``).
    - ``None``: no variable filter — return both.
    """
    filters = list(filters or [])

    if is_not_variable is True:
        filters = [{"field": "notvariable"}, *filters]
    elif is_not_variable is False:
        filters = [{"field": "variable"}, *filters]

    if is_unlocked is True:
        filters = [{"field": "unlocked"}, *filters]

    if link is not None:
        link_value = link.value if isinstance(link, Search_BeastModeLink) else link
        filters = [{"field": "resourceType", "value": link_value}, *filters]

    return {
        "name": name or "",
        "filters": filters,
        "sort": {"field": "name", "ascending": True},
    }


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def search_beastmodes(
    auth: DomoAuth,
    filters: list[dict] | None = None,
    debug_loop: bool = False,
    name: str | None = None,
    is_unlocked: bool | None = None,
    is_not_variable: bool | None = True,
    link: Search_BeastModeLink | None = None,
    *,
    context: RouteContext | None = None,
    return_raw: bool = False,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Search for BeastModes with optional filters.

    Searches for BeastModes (calculated fields) in the Domo instance using
    optional filter criteria. Returns a paginated list of matching BeastModes.

    Args:
        auth: Authentication object containing instance and credentials
        filters: Optional list of filter dictionaries to apply to the search
        debug_loop: Enable detailed loop iteration logging
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData object containing list of BeastModes

    Raises:
        BeastMode_GET_Error: If search operation fails

    Example:
        >>> beastmodes_res = await search_beastmodes(auth)
        >>> for bm in beastmodes_res.response:
        ...     print(f"BeastMode: {bm['name']}, ID: {bm['id']}")
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    offset_params = {
        "offset": "offset",
        "limit": "limit",
    }
    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/functions/search"

    body = generate_beastmode_body(
        name=name,
        filters=filters,
        is_unlocked=is_unlocked,
        is_not_variable=is_not_variable,
        link=link,
    )

    def arr_fn(res) -> list[dict]:
        return res.response["results"]

    res = await gd.looper(
        auth=auth,
        method="POST",
        url=url,
        arr_fn=arr_fn,
        body=body,
        offset_params_in_body=True,
        offset_params=offset_params,
        loop_until_end=True,
        debug_loop=debug_loop,
        return_raw=return_raw,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise BeastMode_GET_Error(res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def search_variables(
    auth: DomoAuth,
    filters: list[dict] | None = None,
    name: str | None = None,
    debug_loop: bool = False,
    *,
    context: RouteContext | None = None,
    return_raw: bool = False,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Search for Domo variables.

    Variables share the Functions API with beast modes; this is
    ``search_beastmodes`` with the ``variable`` filter instead of ``notvariable``.

    Args:
        auth: Authentication object containing instance and credentials.
        filters: Optional extra filter dictionaries.
        name: Optional name to filter by.
        debug_loop: Enable detailed loop iteration logging.
        return_raw: Return raw API response without processing.
        context: Optional RouteContext for request configuration.

    Returns:
        ResponseGetData whose ``response`` is the list of variable function templates.
    """
    return await search_beastmodes(
        auth=auth,
        filters=filters,
        name=name,
        is_not_variable=False,
        debug_loop=debug_loop,
        context=context,
        return_raw=return_raw,
        **context_kwargs,
    )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def lock_beastmode(
    auth: DomoAuth,
    beastmode_id: str,
    is_locked: bool,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Lock or unlock a BeastMode.

    Sets the lock status of a BeastMode to prevent or allow modifications.
    Locked BeastModes cannot be edited or deleted.

    Args:
        auth: Authentication object containing instance and credentials
        beastmode_id: Unique identifier for the BeastMode
        is_locked: True to lock the BeastMode, False to unlock it
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData object containing the updated BeastMode data

    Raises:
        BeastMode_CRUD_Error: If lock/unlock operation fails

    Example:
        >>> result = await lock_beastmode(auth, "beastmode-123", is_locked=True)
        >>> print(f"BeastMode locked: {result.is_success}")
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/functions/template/{beastmode_id}"

    body = {"locked": is_locked}

    res = await gd.get_data(
        auth=auth,
        method="PUT",
        url=url,
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        operation = "lock" if is_locked else "unlock"
        raise BeastMode_CRUD_Error(
            operation=operation,
            entity_id=str(beastmode_id),
            res=res,
        )

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_beastmode_by_id(
    auth: DomoAuth,
    beastmode_id: str,
    include_hidden: bool = False,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Retrieve a specific BeastMode by its ID.

    Fetches details for a single BeastMode identified by its unique ID.
    Returns information about the BeastMode including its formula, name,
    and associated resources.

    Args:
        auth: Authentication object containing instance and credentials
        beastmode_id: Unique identifier for the BeastMode to retrieve
        include_hidden: Include hidden/internal calculations in the response
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        ResponseGetData object containing the specific BeastMode data

    Raises:
        BeastMode_GET_Error: If BeastMode retrieval fails
    SearchBeastModeNotFoundError: If no BeastMode with the specified ID exists

    Example:
        >>> beastmode_res = await get_beastmode_by_id(auth, "1165", include_hidden=True)
        >>> bm_data = beastmode_res.response
        >>> print(f"BeastMode: {bm_data['name']}")
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/functions/template/{beastmode_id}"
    if include_hidden:
        url += "?hidden=true"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        if res.status == 404:
            raise SearchBeastModeNotFoundError(
                search_criteria=f"ID: {beastmode_id}",
                res=res,
            )
        raise BeastMode_GET_Error(
            entity_id=str(beastmode_id),
            res=res,
        )

    return res


# NOTE: not a @gd.route_function — this is a client-side filter over
# search_beastmodes() and returns a plain list (the decorator enforces a
# ResponseGetData return and would raise RouteFunctionResponseTypeError).
async def get_card_beastmodes(
    auth: DomoAuth,
    card_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> list[dict]:
    """
    Get BeastModes associated with a specific card.

    Retrieves all BeastModes that are linked to the specified card.
    This function searches all BeastModes and filters for those with
    links to the given card ID.

    Args:
        auth: Authentication object containing instance and credentials
        card_id: Unique identifier for the card
        return_raw: Return raw API response without filtering
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters (session, debug_api, etc.)

    Returns:
        list of BeastMode dictionaries containing id, name, locked status,
        legacyId, status, and links

    Example:
        >>> card_beastmodes = await get_card_beastmodes(auth, "card-123")
        >>> for bm in card_beastmodes:
        ...     print(f"BeastMode: {bm['name']}")
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    res = await search_beastmodes(
        auth=auth,
        context=context,
    )

    if return_raw:
        return res

    all_bms = res.response

    filter_bms = [
        bm
        for bm in all_bms
        if any(
            True
            for link in bm["links"]
            if link["resource"]["type"] == "CARD" and link["resource"]["id"] == card_id
        )
    ]

    return [
        {
            "id": bm["id"],
            "name": bm["name"],
            "locked": bm["locked"],
            "legacyId": bm["legacyId"],
            "status": bm["status"],
            "links": bm["links"],
        }
        for bm in filter_bms
    ]


# NOTE: not a @gd.route_function — this is a client-side filter over
# search_beastmodes() and returns a plain list (the decorator enforces a
# ResponseGetData return and would raise RouteFunctionResponseTypeError).
async def get_dataset_beastmodes(
    dataset_id: str,
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
):
    # ✅ Correct: Accept context from wrapper and pass it through
    # ❌ DO NOT call RouteContext.build_context() here - the wrapper handles it!
    all_bms = (
        await search_beastmodes(
            auth=auth,
            context=context,
            **context_kwargs,
        )
    ).response

    filter_bms = [
        bm
        for bm in all_bms
        if any(
            True
            for link in bm["links"]
            if link["resource"]["type"] == "DATA_SOURCE"
            and link["resource"]["id"] == dataset_id
        )
    ]

    if return_raw:
        return filter_bms

    return [
        {
            "id": bm["id"],
            "name": bm["name"],
            "locked": bm["locked"],
            "legacyId": bm["legacyId"],
            "status": bm["status"],
            "links": bm["links"],
        }
        for bm in filter_bms
    ]


# NOTE: not a @gd.route_function — this is a client-side aggregation over
# get_card_beastmodes() and returns a plain list (the decorator enforces a
# ResponseGetData return and would raise RouteFunctionResponseTypeError).
async def get_page_beastmodes(
    page_id: str,
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
):
    # ✅ Correct: Accept context from wrapper and pass it through
    # ❌ DO NOT call RouteContext.build_context() here - the wrapper handles it!
    page_definition = (
        await page_routes_core.get_page_definition(
            page_id=page_id, auth=auth, context=context, **context_kwargs
        )
    ).response

    card_ids = [card["id"] for card in page_definition["cards"]]

    # the gather_with_concurrency returns a list (cards in the page) of lists (bms in the card).  use list comprehension to make one big list
    page_card_bms = await dmce.gather_with_concurrency(
        *[
            get_card_beastmodes(card_id=card_id, auth=auth, context=context)
            for card_id in card_ids
        ],
        n=5,
    )
    page_card_bms = [
        bm for card_bms in page_card_bms for bm in card_bms
    ]  # flattens list

    seen_ids: set[str] = set()
    bms = []
    for bm in page_card_bms:
        if bm["id"] not in seen_ids:
            seen_ids.add(bm["id"])
            bms.append(bm)

    return bms


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_beastmode(
    auth: DomoAuth,
    name: str,
    expression: str,
    dataset_id: str,
    data_type: str = "STRING",
    aggregated: bool = False,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a new BeastMode (calculated field) template.

    Args:
        auth: Authentication object containing instance and credentials
        name: Display name for the BeastMode
        expression: SQL-like formula expression
        dataset_id: ID of the dataset to associate the BeastMode with
        data_type: Data type of the result (default: "STRING")
        aggregated: Whether the formula is aggregated (default: False)
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters

    Returns:
        ResponseGetData containing the created BeastMode data

    Raises:
        BeastMode_CRUD_Error: If creation fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/functions/template"

    # The dataset is associated via `links` (resource type DATA_SOURCE), NOT a
    # top-level dataSourceId — sending dataSourceId causes a 500. columnPositions
    # are derived from the backticked columns referenced in the expression.
    column_positions = [
        {"columnName": m.group(0), "columnPosition": m.start()}
        for m in _BACKTICK_COLUMN.finditer(expression)
    ]
    body = {
        "name": name,
        "expression": expression,
        "dataType": data_type,
        "aggregated": aggregated,
        "variable": False,
        "hidden": False,
        "nonAggregatedColumns": [],
        "columnPositions": column_positions,
        "links": [
            {
                "resource": {"type": "DATA_SOURCE", "id": dataset_id},
                "visible": True,
                "active": False,
            }
        ],
    }

    res = await gd.get_data(
        auth=auth,
        method="POST",
        url=url,
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise BeastMode_CRUD_Error(operation="create", res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_beastmode(
    auth: DomoAuth,
    beastmode_id: str,
    name: str | None = None,
    expression: str | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Update an existing BeastMode template.

    Only fields that are not None are included in the update body.

    Args:
        auth: Authentication object containing instance and credentials
        beastmode_id: Unique identifier of the BeastMode to update
        name: New display name (omitted if None)
        expression: New formula expression (omitted if None)
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters

    Returns:
        ResponseGetData containing the updated BeastMode data

    Raises:
        BeastMode_CRUD_Error: If update fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/functions/template/{beastmode_id}"

    body: dict = {}
    if name is not None:
        body["name"] = name
    if expression is not None:
        body["expression"] = expression

    if not body:
        raise BeastMode_CRUD_Error(
            operation="update",
            entity_id=str(beastmode_id),
            message="update_beastmode requires at least one of: name, expression",
        )

    res = await gd.get_data(
        auth=auth,
        method="PUT",
        url=url,
        body=body,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise BeastMode_CRUD_Error(
            operation="update",
            entity_id=str(beastmode_id),
            res=res,
        )

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_beastmode(
    auth: DomoAuth,
    beastmode_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Delete a BeastMode template.

    Args:
        auth: Authentication object containing instance and credentials
        beastmode_id: Unique identifier of the BeastMode to delete
        return_raw: Return raw API response without processing
        context: Optional RouteContext for request configuration
        **context_kwargs: Additional context parameters

    Returns:
        ResponseGetData confirming deletion

    Raises:
        BeastMode_CRUD_Error: If deletion fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/functions/template/{beastmode_id}"

    res = await gd.get_data(
        auth=auth,
        method="DELETE",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise BeastMode_CRUD_Error(
            operation="delete",
            entity_id=str(beastmode_id),
            res=res,
        )

    return res
