"""
Alerts Package

This package provides alert management functionality for Domo's Alerts
(social/v4) product.

Modules:
    exceptions: Exception classes for alert operations
    core: Core alert retrieval functions (list, get, evaluations)
    crud: Create, update, delete, and share operations for alerts
    ownership: Owned-alert listing, owner change, and bulk owner transfer
"""

from .core import get_alert, get_alert_evaluations, list_alerts
from .crud import (
    create_alert,
    delete_alert,
    share_alert,
    update_alert,
    update_alert_message_template,
    update_alert_rules,
)
from .exceptions import Alert_CRUD_Error, Alert_GET_Error
from .ownership import get_owned_alerts, transfer_alerts, update_alert_owner

__all__ = [
    "Alert_CRUD_Error",
    # Exception classes
    "Alert_GET_Error",
    # CRUD functions
    "create_alert",
    "delete_alert",
    "get_alert",
    "get_alert_evaluations",
    # Ownership functions
    "get_owned_alerts",
    # Core functions
    "list_alerts",
    "share_alert",
    "transfer_alerts",
    "update_alert",
    "update_alert_message_template",
    "update_alert_owner",
    "update_alert_rules",
]
