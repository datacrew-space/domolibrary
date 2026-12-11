"""Builder API for constructing Domo alert payloads from scratch.

This mirrors the ``kpi_builder`` pattern: a registry keyed by a friendly
alert-type name, a ``@register_alert_type`` decorator, a polymorphic base
builder, and concrete per-type subclasses.

Each builder accepts high-level parameters (name, resource, threshold, ...)
and produces a dict ready for ``domolibrary.routes.alerts.crud.create_alert``.

Usage::

    from domolibrary.classes.alert_builder import build_alert_payload
    from domolibrary.routes.alerts.crud import create_alert

    body = build_alert_payload(
        "summary_number",
        name="Revenue Alert",
        owner_id=6221504420,
        resource_type="CARD",
        resource_id="546119563",
        resource_name="Total Revenue (Actual)",
        data_source_id="12ae675d-e754-40ef-951b-d9d08afab9fe",
        operation="GREATER_THAN",
        value="1000000",
    )
    res = await create_alert(auth, body=body, context=ctx)

Alert types discovered from 50 existing alerts on a test instance:

    ============== =========== ===================================================
    Friendly name  Domo type   Configurations
    ============== =========== ===================================================
    summary_number SUMMARY_NUMBER  OPERATION, VALUE
    aggregation    AGGREGATION     GROUP, AGGREGATION_TYPE, AGGREGATION, OPERATION, VALUE
    any_row        ANY_ROW         OPERATION, ANY_ROW_PRIMARY_KEYS, ANY_ROW_METADATA_COLUMNS
    column         COLUMN          COLUMN_NAME, COLUMN_ID, COLUMN_STATISTIC, OPERATION, VALUE
    ============== =========== ===================================================
"""

from __future__ import annotations

__all__ = [
    "AggregationAlertBuilder",
    "AlertBuilder",
    "AnyRowAlertBuilder",
    "ColumnAlertBuilder",
    "SummaryNumberAlertBuilder",
    "alert_type_map",
    "build_alert_payload",
    "get_alert_builder_class",
    "get_registered_alert_types",
    "register_alert_type",
]

from dataclasses import dataclass, field
from typing import Any, ClassVar


# ---------------------------------------------------------------------------
# Registry and decorator (mirrors kpi_builder)
# ---------------------------------------------------------------------------

_ALERT_BUILDER_REGISTRY: dict[str, type[AlertBuilder]] = {}
_ALERT_TYPE_MAP: dict[str, str] = {}


def register_alert_type(friendly_name: str, alert_type: str):
    """Decorator registering an [`AlertBuilder`][] subclass.

    Args:
        friendly_name: Human-friendly key (e.g. ``"summary_number"``).
        alert_type: Domo alert ``type`` string (e.g. ``"SUMMARY_NUMBER"``).
    """

    def decorator(cls: type[AlertBuilder]) -> type[AlertBuilder]:
        cls.friendly_name = friendly_name
        cls.alert_type = alert_type
        _ALERT_BUILDER_REGISTRY[friendly_name] = cls
        _ALERT_TYPE_MAP[friendly_name] = alert_type
        return cls

    return decorator


def get_alert_builder_class(friendly_name: str) -> type[AlertBuilder]:
    """Return the builder class registered for a friendly alert-type name.

    Raises:
        ValueError: If the friendly name is not registered.
    """
    cls = _ALERT_BUILDER_REGISTRY.get(friendly_name)
    if cls is None:
        known = ", ".join(sorted(_ALERT_BUILDER_REGISTRY))
        raise ValueError(f"Unknown alert type '{friendly_name}'. Registered: {known}")
    return cls


def get_registered_alert_types() -> list[str]:
    """Return all registered friendly alert-type names."""
    return sorted(_ALERT_BUILDER_REGISTRY)


def alert_type_map() -> dict[str, str]:
    """Return the friendly-name -> Domo-alert-type mapping."""
    return dict(_ALERT_TYPE_MAP)


# ---------------------------------------------------------------------------
# Base builder
# ---------------------------------------------------------------------------


@dataclass
class AlertBuilder:
    """Base builder for a Domo alert payload.

    Subclasses register themselves with [`register_alert_type`][].

    Attributes:
        name: Alert name (shown in Domo UI).
        owner_id: Domo user ID of the alert owner.
        resource_type: ``"CARD"`` or ``"DATASET"``.
        resource_id: ID of the card or dataset the alert monitors.
        resource_name: Display name of the resource.
        data_source_id: The underlying data source ID for filter groups.
            For CARD alerts, this is the dataset backing the card.
            For DATASET alerts, this is the dataset ID itself.
        operation: Comparison operator (e.g. ``"GREATER_THAN"``,
            ``"LESS_THAN"``, ``"GREATER_THAN_EQUAL"``, ``"CHANGES_BY"``,
            ``"ROWS_ADDED"``).
        value: Threshold value as a string (e.g. ``"1000000"``).
        enabled: Whether the alert is active (default True).
        notify_trigger: Whether to send a notification on trigger (default True).
        notify_repeatable: Whether to repeat notifications (default True).
        trigger_frequency: How often the alert is evaluated
            (e.g. ``"Rarely"``, ``"6 per year"``).
        subscriptions: List of subscription dicts (who gets notified).
            If empty, the owner is auto-subscribed.
    """

    friendly_name: ClassVar[str] = ""
    alert_type: ClassVar[str] = ""

    name: str = ""
    owner_id: int = 0
    resource_type: str = "CARD"
    resource_id: str = ""
    resource_name: str = ""
    data_source_id: str = ""
    operation: str = "GREATER_THAN"
    value: str = ""
    enabled: bool = True
    notify_trigger: bool = True
    notify_repeatable: bool = True
    trigger_frequency: str = "Rarely"
    subscriptions: list[dict[str, Any]] = field(default_factory=list)

    # -- assembly helpers ---------------------------------------------------

    def _notify_configurations(self) -> list[dict[str, str]]:
        """The NOTIFY_* configuration tail shared by every alert type."""
        configs: list[dict[str, str]] = []
        if self.notify_repeatable:
            configs.append({"name": "NOTIFY_REPEATABLE_TRIGGER", "value": "true"})
        if self.notify_trigger:
            configs.append({"name": "NOTIFY_TRIGGER", "value": "true"})
        return configs

    def _base_configurations(self) -> list[dict[str, str]]:
        """Build the common configurations for all alert types."""
        return [
            {"name": "OPERATION", "value": self.operation},
            {"name": "VALUE", "value": self.value},
            *self._notify_configurations(),
        ]

    def build_configurations(self) -> list[dict[str, str]]:
        """Build the type-specific configurations. Override in subclasses."""
        return self._base_configurations()

    def build_filter_groups(self) -> list[dict[str, Any]]:
        """Build the filter groups (default: one 'All Rows' group)."""
        return [
            {
                "name": "All Rows",
                "filterGroupId": 0,
                "dataSourceId": self.data_source_id,
                "type": "open",
                "dataSourcePermissions": False,
                "order": 0,
            }
        ]

    def build_subscriptions(self) -> list[dict[str, Any]]:
        """Build the subscription list. If empty, auto-subscribe the owner."""
        if self.subscriptions:
            return self.subscriptions
        if self.owner_id:
            return [
                {
                    "subscriberId": str(self.owner_id),
                    "type": "USER",
                    "subscribedBy": self.owner_id,
                }
            ]
        return []

    def _validate(self) -> None:
        if not self.name:
            raise ValueError(f"{self.friendly_name}: name is required")
        if not self.resource_id:
            raise ValueError(f"{self.friendly_name}: resource_id is required")
        if not self.data_source_id:
            raise ValueError(f"{self.friendly_name}: data_source_id is required")
        if not self.owner_id:
            raise ValueError(f"{self.friendly_name}: owner_id is required")

    # -- public API ---------------------------------------------------------

    def build(self) -> dict[str, Any]:
        """Assemble and return the alert creation payload dict."""
        self._validate()

        return {
            "name": self.name,
            "type": self.alert_type,
            "owner": self.owner_id,
            "active": True,
            "enabled": self.enabled,
            "resourceType": self.resource_type,
            "resourceId": self.resource_id,
            "resourceName": self.resource_name,
            "triggered": False,
            "triggerFrequency": self.trigger_frequency,
            "configurations": self.build_configurations(),
            "filterGroups": self.build_filter_groups(),
            "contextual": False,
            "subscriptions": self.build_subscriptions(),
            "category": "DATA",
        }


# ---------------------------------------------------------------------------
# Concrete builders
# ---------------------------------------------------------------------------


@register_alert_type("summary_number", "SUMMARY_NUMBER")
@dataclass
class SummaryNumberAlertBuilder(AlertBuilder):
    """Alert on a card's summary number crossing a threshold.

    The most common alert type for financial KPIs: "Alert when Net Income
    drops below $X" or "Alert when Revenue exceeds $Y".

    Attributes:
        operation: GREATER_THAN, LESS_THAN, GREATER_THAN_EQUAL,
            LESS_THAN_EQUAL, CHANGES_BY
        value: Threshold value as a string
    """

    resource_type: str = "CARD"
    # Configuration is OPERATION + VALUE + notify tail — identical to the base,
    # so no build_configurations override is needed.


@register_alert_type("aggregation", "AGGREGATION")
@dataclass
class AggregationAlertBuilder(AlertBuilder):
    """Alert on an aggregation of a card's data crossing a threshold.

    Useful for: "Alert when total expenses exceed budget" or
    "Alert when sum of all accounts exceeds $X".

    Attributes:
        group: Group name (default "All Items")
        aggregation_type: Aggregation scope (default "ALL")
        aggregation: Aggregation function (default "SUM")
        operation: GREATER_THAN, LESS_THAN, etc.
        value: Threshold value as a string
    """

    resource_type: str = "CARD"
    group: str = "All Items"
    aggregation_type: str = "ALL"
    aggregation: str = "SUM"

    def build_configurations(self) -> list[dict[str, str]]:
        return [
            {"name": "GROUP", "value": self.group},
            {"name": "AGGREGATION_TYPE", "value": self.aggregation_type},
            {"name": "AGGREGATION", "value": self.aggregation},
            {"name": "OPERATION", "value": self.operation},
            {"name": "VALUE", "value": self.value},
            *self._notify_configurations(),
        ]


@register_alert_type("any_row", "ANY_ROW")
@dataclass
class AnyRowAlertBuilder(AlertBuilder):
    """Alert when rows are added or changed in a dataset.

    Useful for: "Alert when new transactions are loaded" or
    "Alert when any row is added to the GL dataset".

    Attributes:
        operation: ROWS_ADDED (default)
        primary_keys: Comma-separated column names that identify a row
        metadata_columns: Comma-separated column names to include in the alert
    """

    resource_type: str = "DATASET"
    operation: str = "ROWS_ADDED"
    primary_keys: str = ""
    metadata_columns: str = ""

    def build_configurations(self) -> list[dict[str, str]]:
        configs: list[dict[str, str]] = []

        if self.notify_trigger:
            configs.append({"name": "NOTIFY_TRIGGER", "value": "true"})

        configs.append({"name": "OPERATION", "value": self.operation})

        if self.primary_keys:
            configs.append({"name": "ANY_ROW_PRIMARY_KEYS", "value": self.primary_keys})
        if self.metadata_columns:
            configs.append(
                {
                    "name": "ANY_ROW_METADATA_COLUMNS",
                    "value": self.metadata_columns,
                }
            )

        if self.notify_repeatable:
            configs.append({"name": "NOTIFY_REPEATABLE_TRIGGER", "value": "true"})

        return configs


@register_alert_type("column", "COLUMN")
@dataclass
class ColumnAlertBuilder(AlertBuilder):
    """Alert on a column statistic crossing a threshold.

    Useful for: "Alert when unique count of accounts changes" or
    "Alert when null count in a column exceeds N".

    Attributes:
        column_name: Column name to monitor
        column_id: Column ID (usually same as column_name)
        column_statistic: Statistic to watch (UNIQUE_COUNT, NULL_COUNT, etc.)
        operation: GREATER_THAN, LESS_THAN, CHANGES_BY, etc.
        value: Threshold value as a string
    """

    resource_type: str = "DATASET"
    column_name: str = ""
    column_id: str = ""
    column_statistic: str = "UNIQUE_COUNT"

    def build_configurations(self) -> list[dict[str, str]]:
        return [
            {"name": "COLUMN_NAME", "value": self.column_name},
            {"name": "COLUMN_ID", "value": self.column_id or self.column_name},
            {"name": "COLUMN_STATISTIC", "value": self.column_statistic},
            {"name": "OPERATION", "value": self.operation},
            {"name": "VALUE", "value": self.value},
            *self._notify_configurations(),
        ]

    def _validate(self) -> None:
        super()._validate()
        if not self.column_name:
            raise ValueError(f"{self.friendly_name}: column_name is required")


# ---------------------------------------------------------------------------
# Convenience factory
# ---------------------------------------------------------------------------


def build_alert_payload(alert_type: str, **kwargs: Any) -> dict[str, Any]:
    """Build an alert creation payload for a friendly alert-type name.

    Args:
        alert_type: Friendly alert-type name (see
            [`get_registered_alert_types`][]).
        **kwargs: Passed through to the [`AlertBuilder`][] subclass.

    Returns:
        Dict ready for ``create_alert(auth, body=...)``.
    """
    builder_cls = get_alert_builder_class(alert_type)
    builder = builder_cls(**kwargs)
    return builder.build()
