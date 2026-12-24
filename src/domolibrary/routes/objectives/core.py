"""
Core Objectives (Goals) Route Functions

This module provides read (GET) operations for Domo's Goals/Objectives product,
including searching objectives, retrieving personal and team objectives, periods,
events, drafts, and reports.

Functions:
    get_objectives: Search objectives
    get_personal_objectives: List objectives for the current user
    get_team_objectives: List objectives for teams
    get_periods: List objective periods
    get_events: List objective events
    get_objectives_needing_update: List objectives that need an update
    get_objective_drafts: List objective drafts
    get_objectives_report: Get an objectives report (e.g. company report)
"""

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
from ...utils.logging.processors import ResponseGetDataProcessor
from .exceptions import Objectives_GET_Error


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_objectives(
    auth: DomoAuth,
    filter_key_results: bool = False,
    period_id: int | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Search objectives.

    Args:
        auth: Authentication object for API requests
        filter_key_results: Whether to filter out key results from the response
        period_id: Optional period ID to filter objectives by
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing matching objectives

    Raises:
        Objectives_GET_Error: If objective search fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/search"
    params = {"filterKeyResults": filter_key_results}
    if period_id is not None:
        params["periodId"] = period_id

    res = await gd.get_data(
        auth=auth, url=url, method="GET", params=params, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise Objectives_GET_Error(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_personal_objectives(
    auth: DomoAuth,
    filter_key_results: bool = False,
    include_sample_goal: bool = False,
    period_id: int | None = None,
    type: str = "PERSONAL",
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List objectives for the current user's profile.

    Args:
        auth: Authentication object for API requests
        filter_key_results: Whether to filter out key results from the response
        include_sample_goal: Whether to include Domo's sample goal in the response
        period_id: Optional period ID to filter objectives by
        type: Objective type to filter by (e.g. "PERSONAL")
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing personal objectives

    Raises:
        Objectives_GET_Error: If objective retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v2/objectives/profile"
    params = {
        "filterKeyResults": filter_key_results,
        "includeSampleGoal": include_sample_goal,
        "type": type,
    }
    if period_id is not None:
        params["periodId"] = period_id

    res = await gd.get_data(
        auth=auth, url=url, method="GET", params=params, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise Objectives_GET_Error(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_team_objectives(
    auth: DomoAuth,
    filter_key_results: bool = False,
    period_id: int | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List objectives for teams.

    Args:
        auth: Authentication object for API requests
        filter_key_results: Whether to filter out key results from the response
        period_id: Optional period ID to filter objectives by
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing team objectives

    Raises:
        Objectives_GET_Error: If objective retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = (
        f"https://{auth.domo_instance}.domo.com/api/social/v2/objectives/teams-profile"
    )
    params = {"filterKeyResults": filter_key_results}
    if period_id is not None:
        params["periodId"] = period_id

    res = await gd.get_data(
        auth=auth, url=url, method="GET", params=params, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise Objectives_GET_Error(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_periods(
    auth: DomoAuth,
    all: bool = True,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List objective periods.

    Args:
        auth: Authentication object for API requests
        all: Whether to return all periods
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing objective periods

    Raises:
        Objectives_GET_Error: If period retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/periods"
    params = {"all": all}

    res = await gd.get_data(
        auth=auth, url=url, method="GET", params=params, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise Objectives_GET_Error(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_events(
    auth: DomoAuth,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List objective events.

    Args:
        auth: Authentication object for API requests
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing objective events

    Raises:
        Objectives_GET_Error: If event retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/events"

    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)

    if return_raw:
        return res
    if not res.is_success:
        raise Objectives_GET_Error(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_objectives_needing_update(
    auth: DomoAuth,
    filter_key_results: bool = False,
    period_id: int | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List objectives that need an update.

    Args:
        auth: Authentication object for API requests
        filter_key_results: Whether to filter out key results from the response
        period_id: Optional period ID to filter objectives by
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing objectives needing an update

    Raises:
        Objectives_GET_Error: If objective retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/needs-update"
    params = {"filterKeyResults": filter_key_results}
    if period_id is not None:
        params["periodId"] = period_id

    res = await gd.get_data(
        auth=auth, url=url, method="GET", params=params, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise Objectives_GET_Error(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_objective_drafts(
    auth: DomoAuth,
    filter_key_results: bool = False,
    period_id: int | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List objective drafts.

    Args:
        auth: Authentication object for API requests
        filter_key_results: Whether to filter out key results from the response
        period_id: Optional period ID to filter objective drafts by
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing objective drafts

    Raises:
        Objectives_GET_Error: If draft retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v2/objectives/draft"
    params = {"filterKeyResults": filter_key_results}
    if period_id is not None:
        params["periodId"] = period_id

    res = await gd.get_data(
        auth=auth, url=url, method="GET", params=params, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise Objectives_GET_Error(res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_objectives_report(
    auth: DomoAuth,
    filter_key_results: bool = False,
    period_id: int | None = None,
    type: str = "COMPANY",
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get an objectives report (e.g. the company objectives report).

    Args:
        auth: Authentication object for API requests
        filter_key_results: Whether to filter out key results from the response
        period_id: Optional period ID to filter the report by
        type: Report scope type (e.g. "COMPANY", "PERSONAL", "TEAM")
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing the objectives report

    Raises:
        Objectives_GET_Error: If report retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v2/objectives/report"
    params = {"filterKeyResults": filter_key_results, "type": type}
    if period_id is not None:
        params["periodId"] = period_id

    res = await gd.get_data(
        auth=auth, url=url, method="GET", params=params, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise Objectives_GET_Error(res=res)
    return res
