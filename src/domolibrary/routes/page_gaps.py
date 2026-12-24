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


async def post_content_pages_adminsummary(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """POST /api/content/v1/pages/adminsummary - Get pages admin summary.

    Args:
        auth: Authentication object containing Domo credentials.
        body: Request body with admin summary parameters.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the admin summary response.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/pages/adminsummary"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /content/v1/pages/adminsummary failed", res=res)
    return res


async def put_content_pages_bulk_move(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """PUT /api/content/v1/pages/bulk/move - Move multiple pages to a different location.

    Args:
        auth: Authentication object containing Domo credentials.
        body: Request body with page IDs and target location.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the move operation response.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/pages/bulk/move"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="PUT /content/v1/pages/bulk/move failed", res=res)
    return res


async def post_pages_bulk_owners_remove(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """POST /api/content/v1/pages/bulk/owners/remove - Remove owners from multiple pages.

    Args:
        auth: Authentication object containing Domo credentials.
        body: Request body with page IDs and owner IDs to remove.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the removal operation response.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/content/v1/pages/bulk/owners/remove"
    )
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="POST /content/v1/pages/bulk/owners/remove failed", res=res
        )
    return res


async def put_content_pages_pageorder(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """PUT /api/content/v1/pages/pageorder - Update the order of pages.

    Args:
        auth: Authentication object containing Domo credentials.
        body: Request body with page IDs in desired order.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the updated page order response.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/pages/pageorder"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="PUT /content/v1/pages/pageorder failed", res=res)
    return res


async def post_pages_pageid_cards_cardid(
    auth: DomoAuth,
    pageId: str,
    cardId: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """POST /api/content/v1/pages/{pageId}/cards/{cardId} - Perform action on a specific card.

    Args:
        auth: Authentication object containing Domo credentials.
        pageId: ID of the page containing the card.
        cardId: ID of the card to act upon.
        body: Request body with card action parameters.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the card action response.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/pages/{pageId}/cards/{cardId}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="POST /content/v1/pages/{pageId}/cards/{cardId} failed", res=res
        )
    return res


async def put_content_pages_pageid_duplicate(
    auth: DomoAuth,
    pageId: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """PUT /api/content/v1/pages/{pageId}/duplicate - Duplicate a page (synchronous endpoint).

    Args:
        auth: Authentication object containing Domo credentials.
        pageId: ID of the page to duplicate.
        body: Request body with duplication parameters (e.g., new name).
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object with the API's response to the duplication request.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/content/v1/pages/{pageId}/duplicate"
    )
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /content/v1/pages/{pageId}/duplicate failed", res=res
        )
    return res


async def put_content_pages_pageid_duplicateasync(
    auth: DomoAuth,
    pageId: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """PUT /api/content/v1/pages/{pageId}/duplicateAsync - Duplicate a page (async endpoint).

    Args:
        auth: Authentication object containing Domo credentials.
        pageId: ID of the page to duplicate.
        body: Request body with duplication parameters (e.g., new name).
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object with the API's response to the duplication request.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/pages/{pageId}/duplicateAsync"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /content/v1/pages/{pageId}/duplicateAsync failed", res=res
        )
    return res


async def delete_bulk_page_type_id(
    auth: DomoAuth,
    type: str,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """DELETE /api/content/v1/share/bulk/page/{type}/{id} - Remove sharing for a specific page.

    Args:
        auth: Authentication object containing Domo credentials.
        type: Type of sharing entity (e.g., 'user', 'group', 'domain').
        id: ID of the entity whose access is being revoked.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the removal result.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/share/bulk/page/{type}/{id}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="DELETE /content/v1/share/bulk/page/{type}/{id} failed", res=res
        )
    return res


async def get_content_pages_navigation(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """GET /api/content/v2/pages/navigation - Get the page navigation structure.

    Retrieves the hierarchical page structure for use in navigation UI.

    Args:
        auth: Authentication object containing Domo credentials.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the page navigation hierarchy.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v2/pages/navigation"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /content/v2/pages/navigation failed", res=res)
    return res


async def delete_content_pages_analyzer_filterviewid(
    auth: DomoAuth,
    filterViewId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """DELETE /api/content/v3/pages/analyzer/{filterViewId} - Delete a saved analyzer filter view.

    Args:
        auth: Authentication object containing Domo credentials.
        filterViewId: ID of the filter view to delete.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the deletion result.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v3/pages/analyzer/{filterViewId}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="DELETE /content/v3/pages/analyzer/{filterViewId} failed", res=res
        )
    return res


async def get_content_pages_analyzer_filterviewid(
    auth: DomoAuth,
    filterViewId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """GET /api/content/v3/pages/analyzer/{filterViewId} - Get details for a saved analyzer filter view.

    Args:
        auth: Authentication object containing Domo credentials.
        filterViewId: ID of the filter view to retrieve.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the filter view details.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v3/pages/analyzer/{filterViewId}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /content/v3/pages/analyzer/{filterViewId} failed", res=res
        )
    return res


async def put_content_pages_pageid_analyzer(
    auth: DomoAuth,
    pageId: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """PUT /api/content/v3/pages/{pageId}/analyzer - Update analyzer settings for a page.

    Args:
        auth: Authentication object containing Domo credentials.
        pageId: ID of the page whose analyzer settings are being updated.
        body: Request body with new analyzer configuration.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the updated analyzer settings.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/content/v3/pages/{pageId}/analyzer"
    )
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /content/v3/pages/{pageId}/analyzer failed", res=res
        )
    return res


async def get_pages_pageid_analyzer_named(
    auth: DomoAuth,
    pageId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """GET /api/content/v3/pages/{pageId}/analyzer/named - Get named analyzer filter views for a page.

    Retrieves all saved analyzer filter views associated with the specified page.

    Args:
        auth: Authentication object containing Domo credentials.
        pageId: ID of the page whose analyzer views are being retrieved.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the list of named analyzer views.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v3/pages/{pageId}/analyzer/named"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /content/v3/pages/{pageId}/analyzer/named failed", res=res
        )
    return res


async def get_pages_page_id_collections(
    auth: DomoAuth,
    page_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """GET /api/v1/pages/{page_id}/collections - Get collections for a page.

    Retrieves the list of collections that a page belongs to.

    Args:
        auth: Authentication object containing Domo credentials.
        page_id: ID of the page whose collections are being retrieved.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the list of collections for the page.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/pages/{page_id}/collections"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /v1/pages/{page_id}/collections failed", res=res)
    return res


async def post_pages_page_id_collections(
    auth: DomoAuth,
    page_id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """POST /api/v1/pages/{page_id}/collections - Add a page to a collection.

    Adds the specified page to a collection.

    Args:
        auth: Authentication object containing Domo credentials.
        page_id: ID of the page to add to a collection.
        body: Request body with collection ID and other parameters.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the result of adding the page to the collection.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/pages/{page_id}/collections"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /v1/pages/{page_id}/collections failed", res=res)
    return res


async def delete_pages_page_id_collections_page_collection_id(
    auth: DomoAuth,
    page_id: str,
    page_collection_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """DELETE /api/v1/pages/{page_id}/collections/{page_collection_id} - Remove a page from a collection.

    Args:
        auth: Authentication object containing Domo credentials.
        page_id: ID of the page to remove from the collection.
        page_collection_id: ID of the collection membership to delete.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the result of removing the page from the collection.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/pages/{page_id}/collections/{page_collection_id}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="DELETE /v1/pages/{page_id}/collections/{page_collection_id} failed",
            res=res,
        )
    return res


async def put_pages_page_id_collections_page_collection_id(
    auth: DomoAuth,
    page_id: str,
    page_collection_id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """PUT /api/v1/pages/{page_id}/collections/{page_collection_id} - Update page collection membership.

    Updates the metadata or configuration for a page's membership in a collection.

    Args:
        auth: Authentication object containing Domo credentials.
        page_id: ID of the page whose collection membership is being updated.
        page_collection_id: ID of the collection membership to update.
        body: Request body with updated collection membership parameters.
        context: Optional RouteContext for API request configuration.
        **context_kwargs: Additional context parameters (session, debug_api, etc.).

    Returns:
        ResponseGetData object containing the updated collection membership information.

    Raises:
        RouteError: If the API request fails.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/pages/{page_id}/collections/{page_collection_id}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /v1/pages/{page_id}/collections/{page_collection_id} failed",
            res=res,
        )
    return res
