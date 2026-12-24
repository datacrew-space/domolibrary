"""Jupyter authentication classes for Domo."""

from dataclasses import dataclass, field

from ..base.exceptions import AuthError
from ..client.response import ResponseGetData
from ..routes import auth as auth_routes
from ..utils.logging.colored_logger import LogDecoratorConfig, log_call
from ..utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .base import DomoAuth
from .full import DomoFullAuth
from .token import DomoTokenAuth


class DomoJupyterAuth:
    """Mixin for Jupyter auth. Not instantiable alone.

    Provides jupyter_token, service_location, service_prefix validation and
    jupyter_auth_header. Use DomoJupyterFullAuth or DomoJupyterTokenAuth.
    """

    jupyter_token: str
    service_location: str
    service_prefix: str

    def _validate_jupyter(self) -> None:
        """Raise AuthError if any required Jupyter parameter is missing."""
        missing = [
            a
            for a in ("jupyter_token", "service_location", "service_prefix")
            if not getattr(self, a, None)
        ]
        if missing:
            raise AuthError(message=f"Jupyter auth requires: {', '.join(missing)}")

    @property
    def jupyter_auth_header(self) -> dict:
        """Header for Jupyter server API (Authorization: Token ...)."""
        return {"authorization": f"Token {self.jupyter_token}"}


@dataclass
class DomoJupyterFullAuth(DomoJupyterAuth, DomoAuth):
    """Jupyter authentication using full credentials (username/password)."""

    jupyter_token: str = field(repr=False)
    service_location: str
    service_prefix: str

    domo_instance: str
    domo_username: str
    domo_password: str = field(repr=False)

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
        """Initialize auth, validate credentials and Jupyter params, init cache."""
        self._init_auth()
        if not self.domo_username:
            raise AuthError(message="Domo username is required.")
        if not self.domo_password:
            raise AuthError(message="Domo password is required.")
        self._validate_jupyter()
        self._init_cache()

    def _domo_auth_header(self) -> dict:
        """Return Domo-specific auth header (or {} if no token)."""
        return {"x-domo-authentication": self.token} if self.token else {}

    @property
    def auth_header(self) -> dict:
        """Combined Domo + Jupyter headers (no guard — Jupyter token always present)."""
        return {**self._domo_auth_header(), **self.jupyter_auth_header}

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
        """Retrieve the authentication token from product APIs."""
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

    @classmethod
    def convert_auth(
        cls,
        auth: DomoFullAuth,
        jupyter_token: str,
        service_location: str,
        service_prefix: str,
    ) -> "DomoJupyterFullAuth":
        """Create DomoJupyterFullAuth from DomoFullAuth + Jupyter params."""
        return cls(
            domo_instance=auth.domo_instance,
            domo_username=auth.domo_username,
            domo_password=auth.domo_password,
            jupyter_token=jupyter_token,
            service_location=service_location,
            service_prefix=service_prefix,
            token_name=auth.token_name,
            token=auth.token,
            user_id=auth.user_id,
            is_valid_token=auth.is_valid_token,
        )


@dataclass
class DomoJupyterTokenAuth(DomoJupyterAuth, DomoAuth):
    """Jupyter authentication using access tokens."""

    jupyter_token: str = field(repr=False)
    service_location: str
    service_prefix: str

    domo_instance: str
    domo_access_token: str = field(repr=False)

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
        """Initialize auth, validate Jupyter params, init cache."""
        self.token = self.domo_access_token
        if not self.domo_access_token:
            raise AuthError(message="Domo access token is required.")
        self._init_auth()
        self._validate_jupyter()
        self._init_cache()

    def _domo_auth_header(self) -> dict:
        """Return Domo-specific auth header (token always set)."""
        return {"x-domo-developer-token": self.token or self.domo_access_token}

    @property
    def auth_header(self) -> dict:
        """Combined Domo + Jupyter headers (no guard — both tokens always present)."""
        return {**self._domo_auth_header(), **self.jupyter_auth_header}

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
        """Retrieve the access token, validating via who_am_i if needed."""
        if not self.user_id:
            await self.who_am_i(**context_kwargs)
        self.token = self.domo_access_token
        self.is_valid_token = True
        if token_name:
            self.token_name = token_name
        return self.token

    @classmethod
    def convert_auth(
        cls,
        auth: DomoTokenAuth,
        jupyter_token: str,
        service_location: str,
        service_prefix: str,
    ) -> "DomoJupyterTokenAuth":
        """Create DomoJupyterTokenAuth from DomoTokenAuth + Jupyter params."""
        return cls(
            domo_instance=auth.domo_instance,
            domo_access_token=auth.domo_access_token,
            jupyter_token=jupyter_token,
            service_location=service_location,
            service_prefix=service_prefix,
            token_name=auth.token_name,
            token=auth.token,
            user_id=auth.user_id,
            is_valid_token=auth.is_valid_token,
        )
