"""Stream configuration classes organized by platform.

This package provides typed stream configuration classes organized by major
platform (Snowflake, AWS, Domo, Google, etc.). These classes follow the
AccountConfig-style pattern and provide type-safe attribute access.
"""

from ._base import (
    Stream_CRUD_Error,
    Stream_GET_Error,
    StreamConfig_Base,
    register_stream_config,
)
from ._conformed import CONFORMED_PROPERTIES, ConformedProperty
from ._default import Default_StreamConfig
from ._repr import (
    ConformedPropertyReprMixin,
    create_stream_repr,
    get_available_config_keys,
    get_conformed_properties_for_repr,
    get_missing_mappings,
)
from .aws import (
    AmazonAthenaHighBandwidth_StreamConfig,
    AmazonS3AssumeRole_StreamConfig,
    AWSAthena_StreamConfig,
)
from .domo import DatasetCopy_StreamConfig, DomoCSV_StreamConfig
from .google import GoogleSheets_StreamConfig, GoogleSpreadsheets_StreamConfig
from .other import (
    AdobeAnalyticsV2_StreamConfig,
    PostgreSQL_StreamConfig,
    Qualtrics_StreamConfig,
    SharePointOnline_StreamConfig,
)
from .snowflake import (
    Snowflake_StreamConfig,
    SnowflakeKeyPairAuth_StreamConfig,
)

__all__ = [
    "CONFORMED_PROPERTIES",
    "AWSAthena_StreamConfig",
    "AdobeAnalyticsV2_StreamConfig",
    "AmazonAthenaHighBandwidth_StreamConfig",
    "AmazonS3AssumeRole_StreamConfig",
    "ConformedProperty",
    "ConformedPropertyReprMixin",
    "DatasetCopy_StreamConfig",
    "Default_StreamConfig",
    "DomoCSV_StreamConfig",
    "GoogleSheets_StreamConfig",
    "GoogleSpreadsheets_StreamConfig",
    "PostgreSQL_StreamConfig",
    "Qualtrics_StreamConfig",
    "SharePointOnline_StreamConfig",
    "SnowflakeKeyPairAuth_StreamConfig",
    "Snowflake_StreamConfig",
    "StreamConfig_Base",
    "Stream_CRUD_Error",
    "Stream_GET_Error",
    "create_stream_repr",
    "get_available_config_keys",
    "get_conformed_properties_for_repr",
    "get_missing_mappings",
    "register_stream_config",
]
