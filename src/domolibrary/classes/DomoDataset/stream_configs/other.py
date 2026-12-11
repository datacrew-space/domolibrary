"""Other/miscellaneous stream configuration mappings."""

from dataclasses import dataclass, field

from ._base import StreamConfig_Base, register_stream_config

__all__ = [
    "AdobeAnalyticsV2_StreamConfig",
    "PostgreSQL_StreamConfig",
    "Qualtrics_StreamConfig",
    "SharePointOnline_StreamConfig",
]


# ============================================================================
# Typed Stream Config Classes
# ============================================================================


@register_stream_config("adobe-analytics-v2")
@dataclass
class AdobeAnalyticsV2_StreamConfig(StreamConfig_Base):
    """Adobe Analytics v2 stream configuration (typed)."""

    data_provider_type: str = "adobe-analytics-v2"

    query: str = None
    adobe_report_suite_id: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "report_suite_id": "adobe_report_suite_id",
        },
        repr=False,
        init=False,
    )

    _fields_for_export: list[str] = field(
        default_factory=lambda: ["query", "adobe_report_suite_id"],
        repr=False,
        init=False,
    )


@register_stream_config("postgresql")
@dataclass
class PostgreSQL_StreamConfig(StreamConfig_Base):
    """PostgreSQL stream configuration (typed)."""

    data_provider_type: str = "postgresql"

    query: str = None
    database_name: str = None
    schema_name: str = None
    host: str = None
    port: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "databaseName": "database_name",
            "schemaName": "schema_name",
        },
        repr=False,
        init=False,
    )

    _fields_for_export: list[str] = field(
        default_factory=lambda: [
            "query",
            "database_name",
            "schema_name",
            "host",
            "port",
        ],
        repr=False,
        init=False,
    )


@register_stream_config("qualtrics")
@dataclass
class Qualtrics_StreamConfig(StreamConfig_Base):
    """Qualtrics stream configuration (typed)."""

    data_provider_type: str = "qualtrics"

    qualtrics_survey_id: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "survey_id": "qualtrics_survey_id",
        },
        repr=False,
        init=False,
    )

    _fields_for_export: list[str] = field(
        default_factory=lambda: ["qualtrics_survey_id"],
        repr=False,
        init=False,
    )


@register_stream_config("sharepoint-online")
@register_stream_config("sharepointonline")
@dataclass
class SharePointOnline_StreamConfig(StreamConfig_Base):
    """SharePoint Online stream configuration (typed)."""

    data_provider_type: str = "sharepoint-online"

    site_url: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "relativeURL": "site_url",
        },
        repr=False,
        init=False,
    )

    _fields_for_export: list[str] = field(
        default_factory=lambda: ["site_url"],
        repr=False,
        init=False,
    )
