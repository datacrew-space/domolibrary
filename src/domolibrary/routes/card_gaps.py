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


def generate_kpi_card_body(
    dataset_id: str,
    card_title: str,
    chart_type: str = "single-value",
    value_column: str | None = None,
    aggregation: str = "sum",
) -> dict[str, Any]:
    """Generate the payload for PUT /content/v3/cards/kpi.

    Builds a minimal single-metric KPI card definition backed by `dataset_id`.
    """
    return {
        "title": card_title,
        "chartType": chart_type,
        "dataSource": {"dataSourceId": dataset_id},
        "columns": (
            [{"column": value_column, "aggregation": aggregation}]
            if value_column
            else []
        ),
    }


async def create_kpi_card(
    auth: DomoAuth,
    dataset_id: str,
    card_title: str,
    *,
    chart_type: str = "single-value",
    value_column: str | None = None,
    aggregation: str = "sum",
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a KPI card backed by a dataset.

    Convenience wrapper around PUT /content/v3/cards/kpi that builds the card
    body from a dataset id, title, chart type, and value column.
    """
    body = generate_kpi_card_body(
        dataset_id=dataset_id,
        card_title=card_title,
        chart_type=chart_type,
        value_column=value_column,
        aggregation=aggregation,
    )
    return await put_content_cards_kpi(
        auth=auth, body=body, context=context, **context_kwargs
    )


async def post_apps_instances_instanceid_cards(
    auth: DomoAuth,
    instanceId: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/apps/v1/instances/{instanceId}/cards"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="POST /apps/v1/instances/{instanceId}/cards failed", res=res
        )
    return res


async def get_access_users_id_cards(
    auth: DomoAuth,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/content/v1/access/users/{id}/cards"
    )
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /content/v1/access/users/{id}/cards failed", res=res
        )
    return res


async def put_analytics_views_cards_counts(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/analytics/views/cards/counts"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /content/v1/analytics/views/cards/counts failed", res=res
        )
    return res


async def put_analytics_views_cards_increment(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/analytics/views/cards/increment"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /content/v1/analytics/views/cards/increment failed", res=res
        )
    return res


async def post_content_badges_cardid_problems(
    auth: DomoAuth,
    cardId: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/content/v1/badges/{cardId}/problems"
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
            message="POST /content/v1/badges/{cardId}/problems failed", res=res
        )
    return res


async def put_cardid_problems_problemid_states(
    auth: DomoAuth,
    cardId: str,
    problemId: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/badges/{cardId}/problems/{problemId}/states"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /content/v1/badges/{cardId}/problems/{problemId}/states failed",
            res=res,
        )
    return res


async def get_content_cards(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /content/v1/cards failed", res=res)
    return res


async def delete_content_cards_bulk(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/bulk"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="DELETE /content/v1/cards/bulk failed", res=res)
    return res


async def put_content_cards_bulk_pages(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/bulk/pages"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="PUT /content/v1/cards/bulk/pages failed", res=res)
    return res


async def get_content_cards_kpi_palette(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/kpi/palette"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /content/v1/cards/kpi/palette failed", res=res)
    return res


async def get_kpi_cardid_comparemove_datasetid(
    auth: DomoAuth,
    cardId: str,
    datasetId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/kpi/{cardId}/comparemove/{datasetId}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /content/v1/cards/kpi/{cardId}/comparemove/{datasetId} failed",
            res=res,
        )
    return res


async def get_cards_kpi_charttype_options(
    auth: DomoAuth,
    chartType: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/kpi/{chartType}/options"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /content/v1/cards/kpi/{chartType}/options failed", res=res
        )
    return res


async def put_cards_kpi_id_render(
    auth: DomoAuth,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/kpi/{id}/render"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /content/v1/cards/kpi/{id}/render failed", res=res
        )
    return res


async def get_content_cards_minmaxdates(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/minmaxdates"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /content/v1/cards/minmaxdates failed", res=res)
    return res


async def get_content_cards_notebook_id(
    auth: DomoAuth,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/notebook/{id}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /content/v1/cards/notebook/{id} failed", res=res)
    return res


async def put_cards_cardid_datasource_newdatasetid(
    auth: DomoAuth,
    cardId: str,
    newDatasetId: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/{cardId}/datasource/{newDatasetId}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="PUT /content/v1/cards/{cardId}/datasource/{newDatasetId} failed",
            res=res,
        )
    return res


async def get_content_cards_id_details(
    auth: DomoAuth,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/{id}/details"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /content/v1/cards/{id}/details failed", res=res)
    return res


async def delete_content_cards_id_link(
    auth: DomoAuth,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/{id}/link"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="DELETE /content/v1/cards/{id}/link failed", res=res)
    return res


async def get_content_cards_id_link(
    auth: DomoAuth,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/{id}/link"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /content/v1/cards/{id}/link failed", res=res)
    return res


async def post_content_cards_id_link(
    auth: DomoAuth,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/cards/{id}/link"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /content/v1/cards/{id}/link failed", res=res)
    return res


async def get_content_datasources_id_cards(
    auth: DomoAuth,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/datasources/{id}/cards"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /content/v1/datasources/{id}/cards failed", res=res
        )
    return res


async def delete_bulk_badge_type_id(
    auth: DomoAuth,
    type: str,
    id: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/share/bulk/badge/{type}/{id}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="DELETE /content/v1/share/bulk/badge/{type}/{id} failed", res=res
        )
    return res


async def post_bulk_badge_type_id(
    auth: DomoAuth,
    type: str,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/share/bulk/badge/{type}/{id}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="POST /content/v1/share/bulk/badge/{type}/{id} failed", res=res
        )
    return res


async def post_content_cards_adminsummary(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v2/cards/adminsummary"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /content/v2/cards/adminsummary failed", res=res)
    return res


async def get_content_cards_formulausage(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v2/cards/formulausage"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /content/v2/cards/formulausage failed", res=res)
    return res


async def put_content_cards_kpi(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v3/cards/kpi"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="PUT /content/v3/cards/kpi failed", res=res)
    return res


async def put_content_cards_kpi_definition(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v3/cards/kpi/definition"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="PUT /content/v3/cards/kpi/definition failed", res=res)
    return res


async def put_content_cards_kpi_id(
    auth: DomoAuth,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/content/v3/cards/kpi/{id}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="PUT /content/v3/cards/kpi/{id} failed", res=res)
    return res


async def delete_drillpath_drillnumber_drillview_drillpathid(
    auth: DomoAuth,
    cardId: str,
    drillNumber: str,
    drillPathId: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/kpis/{cardId}/drillPath/{drillNumber}/drillView/{drillPathId}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="DELETE",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="DELETE /kpis/{cardId}/drillPath/{drillNumber}/drillView/{drillPathId} failed",
            res=res,
        )
    return res


async def post_kpis_id_history(
    auth: DomoAuth,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/kpis/{id}/history"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /kpis/{id}/history failed", res=res)
    return res


async def post_kpis_id_remove(
    auth: DomoAuth,
    id: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/kpis/{id}/remove"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /kpis/{id}/remove failed", res=res)
    return res


async def get_cards(
    auth: DomoAuth,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/cards"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /v1/cards failed", res=res)
    return res


async def post_cards_chart(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/cards/chart"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /v1/cards/chart failed", res=res)
    return res


async def get_cards_chart_cardurn(
    auth: DomoAuth,
    cardUrn: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/cards/chart/{cardUrn}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /v1/cards/chart/{cardUrn} failed", res=res)
    return res


async def put_cards_chart_cardurn(
    auth: DomoAuth,
    cardUrn: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/cards/chart/{cardUrn}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="PUT /v1/cards/chart/{cardUrn} failed", res=res)
    return res


async def post_cards_chart_cardurn_drill(
    auth: DomoAuth,
    cardUrn: str,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/cards/chart/{cardUrn}/drill"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /v1/cards/chart/{cardUrn}/drill failed", res=res)
    return res


async def get_cards_chart_cardurn_drillpath(
    auth: DomoAuth,
    cardUrn: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = (
        f"https://{auth.domo_instance}.domo.com/api/v1/cards/chart/{cardUrn}/drillpath"
    )
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(
            message="GET /v1/cards/chart/{cardUrn}/drillpath failed", res=res
        )
    return res


async def post_cards_embed_auth(
    auth: DomoAuth,
    body: dict[str, Any] | list[Any] | None = None,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/cards/embed/auth"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body or {},
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="POST /v1/cards/embed/auth failed", res=res)
    return res


async def get_cards_cardurn(
    auth: DomoAuth,
    cardUrn: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    context = RouteContext.build_context(context=context, **context_kwargs)
    url = f"https://{auth.domo_instance}.domo.com/api/v1/cards/{cardUrn}"
    res = await gd.get_data(
        auth=auth,
        url=url,
        method="GET",
        context=context,
    )
    if not res.is_success:
        raise RouteError(message="GET /v1/cards/{cardUrn} failed", res=res)
    return res
