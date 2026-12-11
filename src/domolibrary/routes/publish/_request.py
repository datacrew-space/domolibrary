"""The one request helper shared by the publish routes (private to the package)."""

from __future__ import annotations

from typing import Any

from ...auth.base import DomoAuth
from ...base.exceptions import RouteError
from ...client import (
    get_data as gd,
)
from ...client import (
    response as rgd,
)
from ...client.context import RouteContext
from .exceptions import GET_Publish_Error


async def publish_request(
    auth: DomoAuth,
    path: str,
    *,
    method: str = "GET",
    body: Any = None,
    params: dict | None = None,
    timeout_seconds: int | None = None,
    return_raw: bool = False,
    context: RouteContext | None = None,
    error: type[RouteError] = GET_Publish_Error,
) -> rgd.ResponseGetData:
    """Send one request to ``/api/publish/v2/{path}`` and raise on a failed response.

    ``body``, ``params`` and ``timeout_seconds`` reach ``get_data`` only when given, so
    each route sends the same request it sent before the helper existed.

    Args:
        auth: Authenticated Domo session.
        path: Path below ``/api/publish/v2/``, without a leading slash.
        method: HTTP verb.
        body: JSON body for writes.
        params: Query parameters.
        timeout_seconds: Request timeout in seconds.
        return_raw: Return the response even when it is not a success.
        context: Route context passed through to ``get_data``.
        error: Error class raised on a failed response; called with the response.

    Returns:
        The response from Domo.

    Raises:
        RouteError: ``error`` (``GET_Publish_Error`` by default) when the response
            is not a success and ``return_raw`` is False.
    """
    request_kwargs: dict[str, Any] = {
        "auth": auth,
        "method": method,
        "url": f"https://{auth.domo_instance}.domo.com/api/publish/v2/{path}",
        "context": context,
    }
    if body is not None:
        request_kwargs["body"] = body
    if params is not None:
        request_kwargs["params"] = params
    if timeout_seconds is not None:
        request_kwargs["timeout_seconds"] = timeout_seconds

    res = await gd.get_data(**request_kwargs)

    if return_raw:
        return res

    if not res.is_success:
        raise error(res)

    return res
