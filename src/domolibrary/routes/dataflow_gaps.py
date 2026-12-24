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


async def put_dataprocessing_dataflows_bulk_delete(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/bulk/delete"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /dataprocessing/v1/dataflows/bulk/delete failed", res=res
        )
    return res


async def post_dataprocessing_dataflows_bulk_execute(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/bulk/execute"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="POST /dataprocessing/v1/dataflows/bulk/execute failed", res=res
        )
    return res


async def put_dataprocessing_dataflows_bulk_patch(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/bulk/patch"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /dataprocessing/v1/dataflows/bulk/patch failed", res=res
        )
    return res


async def put_dataprocessing_dataflows_bulk_tag(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/bulk/tag"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /dataprocessing/v1/dataflows/bulk/tag failed", res=res
        )
    return res


async def put_dataflows_bulk_tag_delete(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/bulk/tag/delete"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /dataprocessing/v1/dataflows/bulk/tag/delete failed", res=res
        )
    return res


async def post_dataprocessing_dataflows_previews_run(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/previews/run"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="POST /dataprocessing/v1/dataflows/previews/run failed", res=res
        )
    return res


async def get_dataprocessing_dataflows_timezones(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/timezones"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /dataprocessing/v1/dataflows/timezones failed", res=res
        )
    return res


async def put_dataprocessing_dataflows_id_patch(
    auth: DomoAuth,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/{id}/patch"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /dataprocessing/v1/dataflows/{id}/patch failed", res=res
        )
    return res


async def get_dataprocessing_dataflows_id_subscription(
    auth: DomoAuth,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/{id}/subscription"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /dataprocessing/v1/dataflows/{id}/subscription failed", res=res
        )
    return res


async def delete_dataprocessing_dataflows_id_tags(
    auth: DomoAuth,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/{id}/tags"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="DELETE /dataprocessing/v1/dataflows/{id}/tags failed", res=res
        )
    return res


async def post_dataprocessing_dataflows_id_tags(
    auth: DomoAuth,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/{id}/tags"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="POST /dataprocessing/v1/dataflows/{id}/tags failed", res=res
        )
    return res


async def put_dataprocessing_dataflows_id_tags(
    auth: DomoAuth,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/{id}/tags"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /dataprocessing/v1/dataflows/{id}/tags failed", res=res
        )
    return res


async def delete_dataflows_id_tags_tag(
    auth: DomoAuth,
    id: str,
    tag: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/dataflows/{id}/tags/{tag}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="DELETE /dataprocessing/v1/dataflows/{id}/tags/{tag} failed",
            res=res,
        )
    return res


async def get_automl_job_modelid_explain(
    auth: DomoAuth,
    modelId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/ml/automl/job/{modelId}/explain"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /dataprocessing/v1/ml/automl/job/{modelId}/explain failed",
            res=res,
        )
    return res


async def get_automl_job_modelid_schema(
    auth: DomoAuth,
    modelId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/ml/automl/job/{modelId}/schema"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /dataprocessing/v1/ml/automl/job/{modelId}/schema failed",
            res=res,
        )
    return res


async def get_ml_datasetid_automl_job(
    auth: DomoAuth,
    datasetId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/ml/{datasetId}/automl/job"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /dataprocessing/v1/ml/{datasetId}/automl/job failed", res=res
        )
    return res


async def get_datasetid_automl_job_modelid(
    auth: DomoAuth,
    datasetId: str,
    modelId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v1/ml/{datasetId}/automl/job/{modelId}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /dataprocessing/v1/ml/{datasetId}/automl/job/{modelId} failed",
            res=res,
        )
    return res


async def get_dataprocessing_dataflows_filters_dataflowtype(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/dataprocessing/v2/dataflows/filters/dataflowType"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /dataprocessing/v2/dataflows/filters/dataflowType failed",
            res=res,
        )
    return res


async def get_search_saved(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/search/v1/saved"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /search/v1/saved failed", res=res)
    return res
