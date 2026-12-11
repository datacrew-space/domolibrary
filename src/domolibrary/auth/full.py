"""Full authentication classes for Domo (username/password)."""

from dataclasses import dataclass, field

from ..base.exceptions import AuthError
from ..client.response import ResponseGetData
from ..routes import auth as auth_routes
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .base import DomoAuth


@dataclass
class DomoFullAuth(DomoAuth):
    """Full authentication using Domo username and password.

    This class provides authentication using Domo credentials (username and password)
    to obtain session tokens. It's typically used for direct user authentication
    where username/password login is permitted.

    Attributes:
        domo_instance (str): The Domo instance identifier
        domo_username (str): Domo username for authentication
        domo_password (str): Domo password for authentication (not shown in repr)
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

    domo_instance: str
    domo_username: str
    domo_password: str = field(repr=False)  # pragma: allowlist secret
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
        if not self.domo_username:
            raise AuthError(message="Domo username is required.")
        if not self.domo_password:
            raise AuthError(message="Domo password is required.")
        self._init_cache()

    def _domo_auth_header(self) -> dict:
        """Return Domo-specific auth header (or {} if no token)."""
        return {"x-domo-authentication": self.token} if self.token else {}

    @property
    def auth_header(self) -> dict:
        """Generate the full authentication header specific to product APIs."""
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
        return_raw: bool = False,
        **context_kwargs,
    ) -> str | ResponseGetData:
        """Retrieve the authentication token from product APIs using the provided credentials."""
        res = await auth_routes.get_full_auth(
            auth=None,
            domo_instance=self.domo_instance,
            domo_username=self.domo_username,
            domo_password=self.domo_password,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        if return_raw:
            return res

        if res.is_success and res.response:
            self.is_valid_token = True

            token = str(res.response.get("sessionToken", ""))
            self.token = token
            self.token_name = self.token_name or "full_auth"

        if not self.token:
            raise AuthError(message="Failed to retrieve authentication token")

        return self.token
