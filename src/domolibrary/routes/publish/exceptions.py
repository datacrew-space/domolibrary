"""Exceptions for the publish routes.

``GET_Publish_Error`` and ``CRUD_Publish_Error`` are the base pair: reads and
writes against ``/api/publish/v2``.
"""

from __future__ import annotations

from ...base import exceptions as de
from ...client import response as rgd


__all__ = [
    "CRUD_Publish_Error",
    "GET_PublishContent_Error",
    "GET_PublishStatus_Error",
    "GET_PublishSubscriptions_Error",
    "GET_Publish_Error",
]


class GET_Publish_Error(de.RouteError):
    def __init__(self, res: rgd.ResponseGetData, message: str | None = None):
        super().__init__(res=res, message=message)


class CRUD_Publish_Error(de.RouteError):
    def __init__(self, res: rgd.ResponseGetData, message: str | None = None):
        super().__init__(res=res, message=message)


class GET_PublishContent_Error(GET_Publish_Error):
    """Raised when a publication-content GET returns a non-2xx response."""


class GET_PublishStatus_Error(GET_Publish_Error):
    """Raised when a publication status GET request returns a non-success response."""


class GET_PublishSubscriptions_Error(GET_Publish_Error):
    """Raised when a publish subscription GET request returns a non-success response."""
