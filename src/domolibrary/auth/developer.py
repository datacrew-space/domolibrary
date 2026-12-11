"""Developer authentication classes for Domo (OAuth2 client credentials)."""

from dataclasses import dataclass, field

from ..base.exceptions import AuthError
from ..client.response import ResponseGetData
from ..routes import auth as auth_routes
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .base import DomoAuth


@dataclass
class DomoDeveloperAuth(DomoAuth):
    """Developer authentication using client credentials.

    This authentication method uses OAuth2 client credentials (client ID and secret)
    to obtain bearer tokens. This is typically used for applications built on
    Domo's developer platform and requires developer app registration.

    Attributes:
        domo_client_id (str): OAuth2 client ID from developer app registration
        domo_client_secret (str): OAuth2 client secret (not shown in repr)
        domo_instance (str): The Domo instance identifier
        token_name (str | None): Name identifier for the token
        token (str | None): The bearer token (not shown in repr)
        user_id (str | None): The authenticated user's ID
        is_valid_token (bool): Whether the current token is valid
        cache_responses (bool): Enable HTTP response caching (default: False)
        cache_size (int): Maximum number of cache entries (default: 1000)
        cache_default_ttl (int): Default cache TTL in seconds (default: 300)
        cache_strategy (str | None): Cache invalidation strategy (default: None, uses SMART)
        custom_cache_rules (dict | None): Custom cache invalidation rules (default: None)

    Example:
        >>> auth = DomoDeveloperAuth(
        ...     domo_client_id="your-client-id",
        ...     domo_client_secret="<redacted>",  # pragma: allowlist secret
        ...     domo_instance="mycompany"
        ... )
        >>> token = await auth.get_auth_token()
    """

    domo_client_id: str
    domo_client_secret: str = field(repr=False)  # pragma: allowlist secret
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
        self._init_auth()
        self._init_cache()

    def _domo_auth_header(self) -> dict:
        """Return Domo-specific auth header (or {} if no token)."""
        if self.token:
            return {"Authorization": f"bearer {self.token}"}
        return {}

    @property
    def auth_header(self) -> dict:
        """Generate the authentication header for developer token authentication."""
        self._require_token()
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
        **context_kwargs,
    ) -> str:
        """Retrieve the developer token using client credentials and update internal attributes."""
        res = await auth_routes.get_developer_auth(
            auth=None,
            domo_client_id=self.domo_client_id,
            domo_client_secret=self.domo_client_secret,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        if isinstance(res, ResponseGetData) and res.is_success and res.response:
            self.is_valid_token = True
            self.token = str(
                res.response.get("access_token", "")
                if isinstance(res.response, dict)
                else ""
            )
            self.user_id = (
                res.response.get("userId") if isinstance(res.response, dict) else ""
            )
            if isinstance(self.user_id, int):
                self.user_id = str(self.user_id)
            self.domo_instance = (
                res.response.get("domain", self.domo_instance)
                if isinstance(res.response, dict)
                else ""
            )
            self.token_name = self.token_name or "developer_auth"
            return self.token

        raise AuthError(message="Failed to retrieve developer token")

    async def who_am_i(
        self,
        **context_kwargs,
    ) -> ResponseGetData:
        """Use cached user_id from get_auth_token response (no separate API call)."""
        if not self.user_id:
            await self.get_auth_token(**context_kwargs)
        return ResponseGetData(
            status=200,
            response={"id": self.user_id},
            is_success=True,
        )
