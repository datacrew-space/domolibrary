"""Publication routes: search, read, publish jobs, status and history.

Routes under ``/api/publish/v2/``. Status and history reads are read-only (GET);
publish-job writes raise ``CRUD_Publish_Error``."""

from __future__ import annotations

from typing import Any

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
from .exceptions import (
    CRUD_Publish_Error,
    GET_Publish_Error,
    GET_PublishStatus_Error,
)

__all__ = [
    "create_publish_job",
    "generate_publish_body",
    "get_all_publications_status",
    "get_publication_by_id",
    "get_publication_history",
    "get_publication_status",
    "get_publication_status_by_id",
    "get_publication_summary_counts",
    "get_publications_status",
    "get_publish_subscriptions",
    "refresh_publish_jobs",
    "search_publications",
    "update_publish_job",
]


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def search_publications(
    auth: DomoAuth,
    search_term: str | None = None,
    limit: int = 100,
    offset: int = 0,
    debug_loop: bool = False,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publication/summaries"

    offset_params = {"limit": "limit", "offset": "offset"}

    params = {}
    if search_term:
        params.update({"searchTerm": search_term})

    def arr_fn(res: rgd.ResponseGetData):
        return res.response

    res = await gd.looper(
        auth=auth,
        method="GET",
        limit=limit,
        skip=offset,
        arr_fn=arr_fn,
        fixed_params=params,
        offset_params=offset_params,
        loop_until_end=True,
        debug_loop=debug_loop,
        url=url,
        context=context,
        return_raw=return_raw,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_Publish_Error(res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_by_id(
    auth: DomoAuth,
    publication_id: str,
    timeout_seconds=10,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publication/{publication_id}"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        timeout_seconds=timeout_seconds,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_Publish_Error(res)

    return res


def generate_publish_body(
    url: str,
    sub_domain_ls: list[str],
    content_ls: list[str],
    name: str,
    description: str,
    unique_id: str,
    is_new: bool,
) -> dict:
    if not sub_domain_ls:
        sub_domain_ls = []

    if not content_ls:
        content_ls = []

    body = {
        "id": unique_id,
        "name": name,
        "description": description,
        "domain": url,
        "content": content_ls,
        "subscriberDomain": sub_domain_ls,
        "new": str(is_new).lower(),
    }

    return body  # noqa: RET504


# Creating publish job for a specific subscriber
@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def create_publish_job(
    auth: DomoAuth,
    body: dict,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publication"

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
        raise CRUD_Publish_Error(res)

    return res


# Updating existing publish job with content
@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_publish_job(
    auth: DomoAuth,
    publication_id: str,
    body: dict,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publication/{publication_id}"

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
        raise CRUD_Publish_Error(res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publish_subscriptions(
    auth: DomoAuth,
    publish_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """retrieves a summary of existing subscriptions"""

    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publications/summaries/{publish_id}/subscriptions"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_Publish_Error(res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def refresh_publish_jobs(
    auth: DomoAuth,
    publish_ids: list,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Refreshing list of publish jobs. Typically "instance" = publisher instance"""

    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publication/refresh"

    body = {"publicationIds": publish_ids}

    res = await gd.get_data(
        auth=auth,
        method="PUT",
        url=url,
        body=body,
        context=context,
    )

    if not res.is_success:
        raise CRUD_Publish_Error(res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_status(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the status of the publications (Postman: Get Publication Status).

    ``GET /api/publish/v2/publication/status``

    Args:
        auth: Authenticated Domo session.
        return_raw: If True, return the response without raising on failure.
        context: Optional pre-built route context.
        **context_kwargs: Extra context overrides consumed by ``route_function``.

    Returns:
        The API response.

    Raises:
        GET_PublishStatus_Error: If the response is not successful and ``return_raw`` is False.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publication/status"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_PublishStatus_Error(res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publications_status(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get publications status (Postman: Get Status).

    ``GET /api/publish/v2/publications/status``

    Args:
        auth: Authenticated Domo session.
        return_raw: If True, return the response without raising on failure.
        context: Optional pre-built route context.
        **context_kwargs: Extra context overrides consumed by ``route_function``.

    Returns:
        The API response.

    Raises:
        GET_PublishStatus_Error: If the response is not successful and ``return_raw`` is False.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publications/status"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_PublishStatus_Error(res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_all_publications_status(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the status of all publications (Postman: Get All Publication Status).

    ``GET /api/publish/v2/publications/status/all``

    Args:
        auth: Authenticated Domo session.
        return_raw: If True, return the response without raising on failure.
        context: Optional pre-built route context.
        **context_kwargs: Extra context overrides consumed by ``route_function``.

    Returns:
        The API response.

    Raises:
        GET_PublishStatus_Error: If the response is not successful and ``return_raw`` is False.
    """
    url = (
        f"https://{auth.domo_instance}.domo.com/api/publish/v2/publications/status/all"
    )

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_PublishStatus_Error(res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_status_by_id(
    auth: DomoAuth,
    pub_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the status of one publication (Postman: Get Publication Status By Id).

    ``GET /api/publish/v2/publications/status/{pub_id}``

    Args:
        auth: Authenticated Domo session.
        pub_id: Publication ID.
        return_raw: If True, return the response without raising on failure.
        context: Optional pre-built route context.
        **context_kwargs: Extra context overrides consumed by ``route_function``.

    Returns:
        The API response.

    Raises:
        GET_PublishStatus_Error: If the response is not successful and ``return_raw`` is False.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publications/status/{pub_id}"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_PublishStatus_Error(res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_summary_counts(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get publication summary counts (Postman: Get Publication Summary Counts).

    ``GET /api/publish/v2/publications/summaries/counts``

    Args:
        auth: Authenticated Domo session.
        return_raw: If True, return the response without raising on failure.
        context: Optional pre-built route context.
        **context_kwargs: Extra context overrides consumed by ``route_function``.

    Returns:
        The API response.

    Raises:
        GET_PublishStatus_Error: If the response is not successful and ``return_raw`` is False.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publications/summaries/counts"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_PublishStatus_Error(res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_publication_history(
    auth: DomoAuth,
    publication_id: str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Get the history of one publication (Postman: Get Publication History).

    ``GET /api/publish/v2/publications/{publication_id}/history``

    Args:
        auth: Authenticated Domo session.
        publication_id: Publication ID.
        return_raw: If True, return the response without raising on failure.
        context: Optional pre-built route context.
        **context_kwargs: Extra context overrides consumed by ``route_function``.

    Returns:
        The API response.

    Raises:
        GET_PublishStatus_Error: If the response is not successful and ``return_raw`` is False.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/publish/v2/publications/{publication_id}/history"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if return_raw:
        return res

    if not res.is_success:
        raise GET_PublishStatus_Error(res)

    return res
