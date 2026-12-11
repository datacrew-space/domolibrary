"""Registry of account config classes, keyed by Domo data provider type."""

from ._base import DomoAccount_Config

_ACCOUNT_CONFIG_REGISTRY: dict[str, type[DomoAccount_Config]] = {}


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
