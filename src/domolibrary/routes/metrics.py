from __future__ import annotations

from typing import Any, cast

from ..auth.base import DomoAuth
from ..base import exceptions as dmde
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
    "Metric_CRUD_Error",
    "Metric_GET_Error",
    "get_metrics",
    "get_owned_metrics",
    "transfer_metrics",
    "update_metric_owner",
]


class Metric_GET_Error(dmde.RouteError):
    def __init__(self, res: rgd.ResponseGetData, message: str | None = None):
        super().__init__(res=res, message=message or str(res.response))


class Metric_CRUD_Error(dmde.RouteError):
    def __init__(self, res: rgd.ResponseGetData, message: str | None = None):
        super().__init__(res=res, message=message or str(res.response))


_DEFAULT_FILTER_BODY: dict[str, Any] = {
    "descendingOrderBy": False,
    "filters": {},
    "followed": False,
    "limit": 100,
    "nameContains": "",
    "offset": 0,
    "orderBy": "CREATED",
}


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_metrics(
    auth: DomoAuth,
    filter_body: dict | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Retrieve metrics via the filter endpoint.

    Passes filter_body verbatim when provided; uses sensible defaults otherwise.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/metrics/filter"
    body = filter_body if filter_body is not None else dict(_DEFAULT_FILTER_BODY)

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Metric_GET_Error(res=res)

    return cast(rgd.ResponseGetData, res)


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_owned_metrics(
    auth: DomoAuth,
    user_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Retrieve metrics owned by a specific user."""
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/metrics/filter"
    body = {
        **_DEFAULT_FILTER_BODY,
        "filters": {"OWNER": [user_id]},
    }

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Metric_GET_Error(res=res)

    return cast(rgd.ResponseGetData, res)


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def update_metric_owner(
    auth: DomoAuth,
    metric_id: str,
    to_user_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Transfer ownership of a metric to a different user.

    Note: the domo-toolkit source uses POST (not PUT) for this endpoint.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/metrics/{metric_id}/owner/{to_user_id}"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        context=context,
    )

    if not res.is_success:
        raise Metric_CRUD_Error(
            res=res,
            message=f"Failed to transfer metric {metric_id} to user {to_user_id}",
        )

    return cast(rgd.ResponseGetData, res)


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def transfer_metrics(
    auth: DomoAuth,
    from_user_id: str,
    to_user_id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs: Any,
) -> rgd.ResponseGetData:
    """Transfer all metrics owned by from_user_id to to_user_id."""
    context = RouteContext.build_context(context=context, **context_kwargs)

    owned_res = await get_owned_metrics(
        auth=auth,
        user_id=from_user_id,
        context=context,
    )

    metrics = owned_res.response if isinstance(owned_res.response, list) else []

    for metric in metrics:
        metric_id = str(metric.get("id") or metric.get("metricId") or "")
        if not metric_id:
            continue
        await update_metric_owner(
            auth=auth,
            metric_id=metric_id,
            to_user_id=to_user_id,
            context=context,
        )

    owned_res.response = {
        "transferred": len(metrics),
        "from_user_id": from_user_id,
        "to_user_id": to_user_id,
    }

    return cast(rgd.ResponseGetData, owned_res)
