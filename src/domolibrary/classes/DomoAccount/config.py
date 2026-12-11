from __future__ import annotations

__all__ = [
    "AccountConfig",
    "AccountConfig_ProviderTypeNotDefinedError",
    "AccountConfig_SerializationMismatchError",
    "AccountConfig_UsesOauthError",
    "DomoAccount_Config",
    "DomoAccount_Config_AbstractCredential",
    "DomoAccount_Config_AmazonS3",
    "DomoAccount_Config_AmazonS3Advanced",
    "DomoAccount_Config_AwsAthena",
    "DomoAccount_Config_Bls",
    "DomoAccount_Config_DatasetCopy",
    "DomoAccount_Config_DomoAccessToken",
    "DomoAccount_Config_DomoToS3",
    "DomoAccount_Config_DomoToSalesforce2",
    "DomoAccount_Config_GoogleSheets",
    "DomoAccount_Config_Governance",
    "DomoAccount_Config_HighBandwidthConnector",
    "DomoAccount_Config_Json5",
    "DomoAccount_Config_OAuthBase",
    "DomoAccount_Config_Salesforce",
    "DomoAccount_Config_Snowflake",
    "DomoAccount_Config_SnowflakeFederated",
    "DomoAccount_Config_SnowflakeInternalUnload",
    "DomoAccount_Config_SnowflakeKeyPairAuthentication",
    "DomoAccount_Config_SnowflakeKeyPairInternalManagedUnload",
    "DomoAccount_Config_SnowflakeKeyPairUnload_V2",
    "DomoAccount_Config_SnowflakeKeyPairWriteback",
    "DomoAccount_Config_SnowflakeUnload",
    "DomoAccount_Config_SnowflakeUnloadAdvancedPartition",
    "DomoAccount_Config_SnowflakeUnload_V2",
    "DomoAccount_Config_SnowflakeWriteback",
    "DomoAccount_Config_Squareup",
    "DomoAccount_NoConfig",
    "DomoAccount_NoConfig_OAuthError",
    "register_account_config",
]

from dataclasses import dataclass
from enum import Enum

from ...base.base import DomoEnumMixin
from ...base.exceptions import ClassError

# Import base config class and exceptions - must be before registry setup
from .account_configs._base import (
    AccountConfig_SerializationMismatchError,
    DomoAccount_Config,
)

# ============================================================================
# Exceptions
# ============================================================================


class AccountConfig_UsesOauthError(ClassError):
    def __init__(self, cls_instance, data_provider_type):
        super().__init__(
            cls_instance=cls_instance,
            message=f"data provider type {data_provider_type} uses OAuth and therefore wouldn't return a Config object",
        )


class AccountConfig_ProviderTypeNotDefinedError(ClassError):
    def __init__(self, cls_instance, data_provider_type):
        super().__init__(
            cls_instance=cls_instance,
            message=f"data provider type {data_provider_type} not defined yet. Extend the AccountConfig class",
        )


# ============================================================================
# Registry and Decorator
# ============================================================================

# Registry to store account config classes
_ACCOUNT_CONFIG_REGISTRY: dict[str, type[DomoAccount_Config]] = {}

# OAuth providers that don't have config classes
_OAUTH_PROVIDERS = {"google-spreadsheets"}


def register_account_config(data_provider_type: str):
    """Decorator to register a DomoAccount_Config subclass.

    Args:
        data_provider_type: The data provider type identifier (e.g., 'snowflake')

    Example:
        @register_account_config('snowflake')
        @dataclass
        class DomoAccount_Config_Snowflake(DomoAccount_Config):
            account: str = None
            username: str = None
            password: str = field(repr=False, default=None)
            role: str = None
    """

    def decorator(cls: type[DomoAccount_Config]) -> type[DomoAccount_Config]:
        _ACCOUNT_CONFIG_REGISTRY[data_provider_type] = cls
        return cls

    return decorator


# ============================================================================
# Base Classes
# ============================================================================


@dataclass
class DomoAccount_NoConfig_OAuthError(DomoAccount_Config):
    is_oauth: bool = True

    def __super_init__(self):
        raise AccountConfig_UsesOauthError(
            cls_instance=self, data_provider_type=self.data_provider_type
        )


@dataclass
class DomoAccount_NoConfig(DomoAccount_Config):
    is_oauth: bool = False

    def __super_init__(self):
        raise AccountConfig_ProviderTypeNotDefinedError(
            cls_instance=self, data_provider_type=self.data_provider_type
        )


# ============================================================================
# Import platform-specific configurations to trigger registration
# ============================================================================

# Import all mappings from the account_configs subfolder
# This triggers the @register_account_config decorators and populates _ACCOUNT_CONFIG_REGISTRY

# Re-export all config classes for backwards compatibility
from .account_configs.aws import (
    DomoAccount_Config_AmazonS3,
    DomoAccount_Config_AmazonS3Advanced,
    DomoAccount_Config_AwsAthena,
    DomoAccount_Config_DomoToS3,
    DomoAccount_Config_HighBandwidthConnector,
)
from .account_configs.domo import (
    DomoAccount_Config_AbstractCredential,
    DomoAccount_Config_DatasetCopy,
    DomoAccount_Config_DomoAccessToken,
    DomoAccount_Config_Governance,
)
from .account_configs.misc import (
    DomoAccount_Config_Bls,
    DomoAccount_Config_DomoToSalesforce2,
    DomoAccount_Config_GoogleSheets,
    DomoAccount_Config_Json5,
    DomoAccount_Config_OAuthBase,
    DomoAccount_Config_Salesforce,
    DomoAccount_Config_Squareup,
)
from .account_configs.snowflake import (
    DomoAccount_Config_Snowflake,
    DomoAccount_Config_SnowflakeFederated,
    DomoAccount_Config_SnowflakeInternalUnload,
    DomoAccount_Config_SnowflakeKeyPairAuthentication,
    DomoAccount_Config_SnowflakeKeyPairInternalManagedUnload,
    DomoAccount_Config_SnowflakeKeyPairUnload_V2,
    DomoAccount_Config_SnowflakeKeyPairWriteback,
    DomoAccount_Config_SnowflakeUnload,
    DomoAccount_Config_SnowflakeUnload_V2,
    DomoAccount_Config_SnowflakeUnloadAdvancedPartition,
    DomoAccount_Config_SnowflakeWriteback,
)

# ============================================================================
# AccountConfig Enum (auto-built from registry)
# ============================================================================


class _AccountConfigBase(DomoEnumMixin, Enum):
    """Methods-only base for AccountConfig — intentionally has no data members.

    AccountConfig is built dynamically from _ACCOUNT_CONFIG_REGISTRY (which is
    fully populated by the imports above), so every ``@register_account_config``
    class automatically becomes a real enum member.  No manual listing is
    required; adding a new config class and decorator is sufficient.
    """

    @staticmethod
    def normalize_provider_type(provider_type: str) -> str:
        """Normalize provider type to standard format (lowercase with hyphens)."""
        return provider_type.lower().replace("_", "-")

    @classmethod
    def _missing_(cls, value):
        """Handle provider types not already present as real enum members.

        This path is reached only for types registered *after* AccountConfig
        was built (e.g. in tests or plugins) or for truly unknown types.
        """
        normalized = cls.normalize_provider_type(value)

        if normalized in _ACCOUNT_CONFIG_REGISTRY:
            config_class = _ACCOUNT_CONFIG_REGISTRY[normalized]
            return cls._create_pseudo_member(normalized, config_class)

        if normalized in _OAUTH_PROVIDERS:
            return None

        return None


# Build AccountConfig as a proper Enum subclass of _AccountConfigBase.
#
# _AccountConfigBase has no data members, so Python's Enum rules allow
# extending it.  The functional-API call routes through EnumMeta._create_(),
# which uses _AccountConfigBase as the base, giving the new class all the
# methods above.  Every entry in the registry becomes a real member, so
# attribute-style access (AccountConfig.domo_access_token) and value-style
# access (AccountConfig("domo-access-token")) both work without _missing_.
#
# Usage:
#   config = AccountConfig.domo_access_token.value(domo_access_token="abc")
AccountConfig: type[_AccountConfigBase] = _AccountConfigBase(
    "AccountConfig",
    {
        "default": None,
        **{
            provider_type.replace("-", "_"): config_cls
            for provider_type, config_cls in _ACCOUNT_CONFIG_REGISTRY.items()
        },
    },
)
