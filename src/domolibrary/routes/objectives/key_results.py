"""
Key Result Route Functions

This module provides read, create, update, and delete operations for objective
key results, including their chart data, historical values, and tag assignments.

Functions:
    get_key_result_chart: Get chart data for a key result
    get_key_result_values: Get historical values for a key result
    create_key_result: Create a new key result
    update_key_result: Update an existing key result
    update_key_result_tags: Replace the tags assigned to a key result
    delete_key_result: Delete a key result
    generate_create_key_result_body: Helper to generate key result creation payload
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
from .exceptions import KeyResult_CRUD_Error, KeyResult_GET_Error


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_key_result_chart(
    auth: DomoAuth,
    key_result_id: int | str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get chart data for a key result.

    Args:
        auth: Authentication object for API requests
        key_result_id: ID of the key result
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing key result chart data

    Raises:
        KeyResult_GET_Error: If chart retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/key-results/{key_result_id}/chart"

    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)

    if return_raw:
        return res
    if not res.is_success:
        raise KeyResult_GET_Error(key_result_id=str(key_result_id), res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def get_key_result_values(
    auth: DomoAuth,
    key_result_id: int | str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get historical values for a key result.

    Args:
        auth: Authentication object for API requests
        key_result_id: ID of the key result
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing key result values

    Raises:
        KeyResult_GET_Error: If value retrieval fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/key-results/{key_result_id}/values"

    res = await gd.get_data(auth=auth, url=url, method="GET", context=context)

    if return_raw:
        return res
    if not res.is_success:
        raise KeyResult_GET_Error(key_result_id=str(key_result_id), res=res)
    return res


def generate_create_key_result_body(
    name: str,
    owner_id: int,
    owner_type: str = "USER",
    owners: list[dict] | None = None,
    state: str = "OPEN",
    description: str | None = None,
    alert_id: int | None = None,
    resource_id: str | None = None,
    resource_type: str | None = None,
    data_achievement_score: float = 0.0,
    measurement: str = "",
    start_value: float = 0,
    current_value: float = 0,
    target_value: float = 0,
    status: str = "NOT_STARTED",
    color_value: str = "#F34847",
    operator: str = "GREATER_THAN_EQUALS_TO",
) -> dict:
    """Generate payload for key result creation.

    Returns the full `{"keyResult": {...}}` envelope expected by the create
    key result endpoint.
    """
    return {
        "keyResult": {
            "state": state,
            "ownerId": owner_id,
            "ownerType": owner_type,
            "owners": owners or [{"ownerId": owner_id, "ownerType": owner_type}],
            "alertId": alert_id,
            "resourceId": resource_id,
            "resourceType": resource_type,
            "name": name,
            "description": description,
            "dataAchievementScore": data_achievement_score,
            "measurement": measurement,
            "startValue": start_value,
            "currentValue": current_value,
            "targetValue": target_value,
            "status": status,
            "colorValue": color_value,
            "operator": operator,
        }
    }


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def create_key_result(
    auth: DomoAuth,
    name: str | None = None,
    owner_id: int | None = None,
    payload: dict | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Create a new key result.

    Args:
        auth: Authentication object for API requests
        name: Name for the new key result
        owner_id: Owner ID for the new key result
        payload: Pre-built `{"keyResult": {...}}` payload (overrides
            name/owner_id, see generate_create_key_result_body for the full
            set of supported fields)
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing the created key result

    Raises:
        KeyResult_CRUD_Error: If key result creation fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    payload = payload or generate_create_key_result_body(name=name, owner_id=owner_id)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/key-results"

    res = await gd.get_data(
        auth=auth, url=url, method="POST", body=payload, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise KeyResult_CRUD_Error(operation="create", key_result_id=name, res=res)
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def update_key_result(
    auth: DomoAuth,
    key_result_id: int | str,
    payload: dict,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Update an existing key result.

    Args:
        auth: Authentication object for API requests
        key_result_id: ID of the key result to update
        payload: Updated key result payload
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object containing the updated key result

    Raises:
        KeyResult_CRUD_Error: If key result update fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/key-results/{key_result_id}"

    res = await gd.get_data(
        auth=auth, url=url, method="PUT", body=payload, context=context
    )

    if return_raw:
        return res
    if not res.is_success:
        raise KeyResult_CRUD_Error(
            operation="update", key_result_id=str(key_result_id), res=res
        )
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def update_key_result_tags(
    auth: DomoAuth,
    key_result_id: int | str,
    tag_ids: list[int],
    period_id: int | None = None,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Replace the tags assigned to a key result.

    Args:
        auth: Authentication object for API requests
        key_result_id: ID of the key result to tag
        tag_ids: List of tag IDs to assign to the key result, e.g. [1]
        period_id: Optional period ID query parameter
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object confirming the tag update

    Raises:
        KeyResult_CRUD_Error: If tag update fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/key-results/{key_result_id}/tags"
    params = {}
    if period_id is not None:
        params["periodId"] = period_id

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="PUT",
        body=tag_ids,
        params=params,
        context=context,
    )

    if return_raw:
        return res
    if not res.is_success:
        raise KeyResult_CRUD_Error(
            operation="update tags", key_result_id=str(key_result_id), res=res
        )
    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(result_processor=ResponseGetDataProcessor()),
)
async def delete_key_result(
    auth: DomoAuth,
    key_result_id: int | str,
    return_raw: bool = False,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Delete a key result.

    Args:
        auth: Authentication object for API requests
        key_result_id: ID of the key result to delete
        return_raw: Return raw response without processing
        context: RouteContext for request configuration

    Returns:
        ResponseGetData object confirming deletion

    Raises:
        KeyResult_CRUD_Error: If key result deletion fails
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/social/v1/objectives/key-results/{key_result_id}"

    res = await gd.get_data(auth=auth, url=url, method="DELETE", context=context)

    if return_raw:
        return res
    if not res.is_success:
        raise KeyResult_CRUD_Error(
            operation="delete", key_result_id=str(key_result_id), res=res
        )
    return res
