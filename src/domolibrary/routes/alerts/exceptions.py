"""
Alerts Route Exception Classes

This module contains all exception classes used by alert route functions.

Exception Classes:
    Alert_GET_Error: Raised when alert retrieval operations fail
    Alert_CRUD_Error: Raised when alert create/update/delete operations fail
"""

from __future__ import annotations

from ...base.exceptions import RouteError


class Alert_GET_Error(RouteError):
    """Raised when alert retrieval operations fail."""

    def __init__(self, alert_id: str | None = None, res=None, **kwargs):
        super().__init__(
            message="Alert retrieval failed",
            entity_id=alert_id,
            res=res,
            **kwargs,
        )


class Alert_CRUD_Error(RouteError):
    """Raised when alert create, update, or delete operations fail."""

    def __init__(
        self,
        operation: str = "CRUD",
        alert_id: str | None = None,
        res=None,
        message: str | None = None,
        **kwargs,
    ):
        if not message:
            message = f"Alert {operation} operation failed"
        super().__init__(message=message, entity_id=alert_id, res=res, **kwargs)
