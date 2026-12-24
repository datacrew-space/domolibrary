"""Token-based authentication classes for Domo (access tokens)."""

from dataclasses import dataclass, field

from ..base.exceptions import AuthError
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .base import DomoAuth


@dataclass
class DomoTokenAuth(DomoAuth):
    """Token-based authentication using pre-generated access tokens.

    This authentication method uses access tokens generated from Domo's admin panel
    (Admin > Access Tokens). This is particularly useful in environments where
    direct username/password authentication is not permitted or for automated systems.

    Attributes:
        domo_access_token (str): Pre-generated access token (not shown in repr)
        domo_instance (str): The Domo instance identifier
        token_name (str | None): Name identifier for the token
        token (str | None): The authentication token (not shown in repr)
        user_id (str | None): The authenticated user's ID
        is_valid_token (bool): Whether the current token is valid
        cache_responses (bool): Enable HTTP response caching (default: False)
        cache_size (int): Maximum number of cache entries (default: 1000)
        cache_default_ttl (int): Default cache TTL in seconds (default: 300)
        cache_strategy (str | None): Cache invalidation strategy (default: None, uses SMART)
        custom_cache_rules (dict | None): Custom cache invalidation rules (default: None)
    """

    domo_access_token: str = field(repr=False)
    domo_instance: str

    token_name: str | None = None
    token: str | None = field(default=None, repr=False)
    user_id: str | None = None
    is_valid_token: bool = False

    cache_responses: bool = False
    cache_size: int = 1000
    cache_default_ttl: int = 300
    cache_strategy: str | None = None
    custom_cache_rules: dict[str, list[str]] | None = None

    def __post_init__(self) -> None:
        """Initialize auth and cache after dataclass creation."""
        self.token = self.domo_access_token
        if not self.token:
            raise AuthError(message="Domo access token is required.")
        self._init_auth()
        self._init_cache()

    def _domo_auth_header(self) -> dict:
        """Return Domo-specific auth header (token always set from __post_init__)."""
        return {"x-domo-developer-token": self.token or self.domo_access_token}

    @property
    def auth_header(self) -> dict:
        """Generate the authentication header for access token based authentication."""
        return self._domo_auth_header()

    @log_call(
        level_name="auth",
        config=LogDecoratorConfig(
            entity_extractor=DomoEntityExtractor(),
            result_processor=DomoEntityResultProcessor(),
        ),
    )
    async def get_auth_token(
        self,
        token_name: str | None = None,
        **context_kwargs,
    ) -> str:
        """Retrieve the access token, updating internal attributes as necessary."""
        if not self.user_id:
            await self.who_am_i(**context_kwargs)

        self.token = self.domo_access_token
        self.is_valid_token = True

        if token_name:
            self.token_name = token_name

        return self.token
