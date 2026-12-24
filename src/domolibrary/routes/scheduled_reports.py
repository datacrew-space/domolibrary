from __future__ import annotations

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
    "ReportSchedule_GET_Error",
    "ReportSchedule_SEND_Error",
    "get_report_schedule_by_id",
    "get_report_schedules",
    "send_report_now_by_schedule_id",
    "send_report_now_by_view_id",
]


class ReportSchedule_GET_Error(RouteError):
    def __init__(
        self,
        schedule_id: str | None = None,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or "Report schedule retrieval failed",
            entity_id=schedule_id,
            res=res,
            **kwargs,
        )


class ReportSchedule_SEND_Error(RouteError):
    def __init__(
        self,
        entity_id: str | None = None,
        message: str | None = None,
        res=None,
        **kwargs,
    ):
        super().__init__(
            message=message or "Report send-now operation failed",
            entity_id=entity_id,
            res=res,
            **kwargs,
        )


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_report_schedules(
    auth: DomoAuth,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/reportschedules"
    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if not res.is_success:
        raise ReportSchedule_GET_Error(res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def get_report_schedule_by_id(
    auth: DomoAuth,
    schedule_id: str,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/reportschedules/{schedule_id}"
    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if not res.is_success:
        raise ReportSchedule_GET_Error(schedule_id=schedule_id, res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def send_report_now_by_schedule_id(
    auth: DomoAuth,
    schedule_id: str,
    recipients: list[dict],
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Trigger an immediate send of a Report Builder distribution by schedule ID.

    Args:
        auth: Domo authentication object
        schedule_id: The ID of the report schedule to trigger
        recipients: List of recipient dicts, e.g. [{"type": "EMAIL", "value": "user@example.com"}]
        context: Optional RouteContext

    Returns:
        ResponseGetData — 202 Accepted on success

    Raises:
        ReportSchedule_SEND_Error: If the send operation fails
    """
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/reportschedules/{schedule_id}/sendnow"
    res = await gd.get_data(
        auth=auth,
        method="POST",
        url=url,
        body=recipients,
        context=context,
    )

    if not res.is_success:
        raise ReportSchedule_SEND_Error(entity_id=schedule_id, res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def send_report_now_by_view_id(
    auth: DomoAuth,
    view_id: str,
    recipients: list[dict],
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """
    Trigger an immediate send of a Report Builder distribution by view ID.

    Args:
        auth: Domo authentication object
        view_id: The Report Builder view ID to trigger
        recipients: List of recipient dicts, e.g. [{"type": "EMAIL", "value": "user@example.com"}]
        context: Optional RouteContext

    Returns:
        ResponseGetData — 202 Accepted on success

    Raises:
        ReportSchedule_SEND_Error: If the send operation fails
    """
    url = f"https://{auth.domo_instance}.domo.com/api/content/v1/reportschedules/views/{view_id}/sendNow"
    res = await gd.get_data(
        auth=auth,
        method="POST",
        url=url,
        body=recipients,
        context=context,
    )

    if not res.is_success:
        raise ReportSchedule_SEND_Error(entity_id=view_id, res=res)

    return res
