"""Dataflow tag route operations."""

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
from .exceptions import CRUD_Dataflow_Error, GET_Dataflow_Error

__all__ = [
    "generate_tag_body",
    "get_dataflow_tags_by_id",
    "put_dataflow_tags_by_id",
]


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_dataflow_tags_by_id(
    auth: DomoAuth,
    dataflow_id: int,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/{dataflow_id}/tags"

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )

    if not res.is_success:
        raise GET_Dataflow_Error(res=res)

    return res


def generate_tag_body(dataflow_id: str, tag_ls: list[str]) -> dict:
    return {"flowId": dataflow_id, "tags": tag_ls}


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def put_dataflow_tags_by_id(
    auth: DomoAuth,
    dataflow_id: int,
    tag_ls: list[str],
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/{dataflow_id}/tags"

    body = generate_tag_body(dataflow_id=dataflow_id, tag_ls=tag_ls)

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise CRUD_Dataflow_Error(res=res)

    return res
