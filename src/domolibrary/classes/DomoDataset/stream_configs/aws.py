"""AWS stream configuration mappings."""

from dataclasses import dataclass, field

from ._base import StreamConfig_Base, register_stream_config

__all__ = [
    "AWSAthena_StreamConfig",
    "AmazonAthenaHighBandwidth_StreamConfig",
    "AmazonS3AssumeRole_StreamConfig",
]


# ============================================================================
# Typed Stream Config Classes
# ============================================================================


@register_stream_config("aws-athena")
@dataclass
class AWSAthena_StreamConfig(StreamConfig_Base):
    """AWS Athena stream configuration (typed)."""

    data_provider_type: str = "aws-athena"

    query: str = None
    database_name: str = None
    table_name: str = None

    _fields_for_export: list[str] = field(
        default_factory=lambda: ["query", "database_name", "table_name"],
        repr=False,
        init=False,
    )


@register_stream_config("amazon-athena-high-bandwidth")
@dataclass
class AmazonAthenaHighBandwidth_StreamConfig(StreamConfig_Base):
    """Amazon Athena high bandwidth stream configuration (typed)."""

    data_provider_type: str = "amazon-athena-high-bandwidth"

    query: str = None
    database_name: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "enteredCustomQuery": "query",
        },
        repr=False,
        init=False,
    )

    _fields_for_export: list[str] = field(
        default_factory=lambda: ["query", "database_name"],
        repr=False,
        init=False,
    )


@register_stream_config("amazon_s3_assumerole")
@register_stream_config("amazon-s3-assume-role")
@dataclass
class AmazonS3AssumeRole_StreamConfig(StreamConfig_Base):
    """Amazon S3 assume role stream configuration (typed)."""

    data_provider_type: str = "amazon_s3_assumerole"

    files_discovery: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "filesDiscovery": "files_discovery",
        },
        repr=False,
        init=False,
    )

    _fields_for_export: list[str] = field(
        default_factory=lambda: ["files_discovery"],
        repr=False,
        init=False,
    )
