"""Base authentication classes for Domo authentication."""

import logging
from abc import ABC, abstractmethod

import httpx

from ..base.exceptions import AuthError
from ..client.response import ResponseGetData
from ..utils.logging import (
    DomoEntityExtractor,
    DomoEntityResultProcessor,
    LogDecoratorConfig,
    flush_logs,
    log_call,
)
from ..utils.logging import get_colored_logger

logger = get_colored_logger()
_stdlib_logger = logging.getLogger(__name__)


class DomoAuth(ABC):
    """Abstract contract for Domo authentication implementations.

    All concrete auth classes must inherit from this class and provide
    the required authentication surface used by routes and entities.
    """

    domo_instance: str
    token_name: str | None
    token: str | None
    user_id: str | None
    is_valid_token: bool

    def _init_auth(self) -> None:
        """Validate domo_instance and set default token_name. Call from __post_init__."""
        if not self.domo_instance:
            raise AuthError(message="Domo instance is required. Example: 'mycompany'")
        if not self.token_name:
            self.token_name = self.domo_instance

    def _init_cache(self) -> None:
        """Initialize cache config and cached session. Call from __post_init__."""
        self._cache_config = {
            "cache_responses": getattr(self, "cache_responses", False),
            "cache_size": getattr(self, "cache_size", 1000),
            "default_ttl": getattr(self, "cache_default_ttl", 300),
            "cache_strategy": getattr(self, "cache_strategy", None),
            "custom_cache_rules": getattr(self, "custom_cache_rules", None),
        }
        # Pooled session reused across calls (connection/handshake amortization).
        # Held open until close_session() or the auth is garbage-collected.
        self._cached_session = None

    async def close_session(self) -> None:
        """Close and drop the pooled session cached on this auth, if any.

        A reused session is otherwise held open until the auth is GC'd. Call this
        (or use the auth as an async context manager) for clean teardown::

            async with DomoTokenAuth(...) as auth:
                await DomoCard.create(auth=auth, ...)   # reuses one pooled session
            # session closed here
        """
        session = getattr(self, "_cached_session", None)
        if session is not None:
            try:
                if not getattr(session, "is_closed", False):
                    await session.aclose()
            finally:
                self._cached_session = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            await self.close_session()
        finally:
            await self._flush_logs_on_exit(body_raised=exc_type is not None)

    @staticmethod
    async def _flush_logs_on_exit(*, body_raised: bool) -> None:
        """Flush buffered log records so a script ending here keeps them (#1810).

        On a clean exit a flush failure propagates. When the ``async with`` body
        already raised, it is logged with its traceback instead, so the user's
        own exception is the one that surfaces.
        """
        if not body_raised:
            await flush_logs()
            return
        # cl's own flush swallows per-handler failures, so what can still escape
        # is open-ended (a custom handler, a bad DOMOLIBRARY_LOG_STREAM). This is a
        # logging side effect, not a domain operation: it must never mask the
        # caller's exception.
        try:
            await flush_logs()
        except Exception:
            # stdlib logging: the project logger is the thing that just failed.
            _stdlib_logger.exception("flush_logs failed while handling an exception")

    def _require_token(self) -> None:
        """Raise AuthError if self.token is not set."""
        if not self.token:
            raise AuthError(
                message=f"{self.__class__.__name__}: token not set -- call get_auth_token() first"
            )

    @property
    def url_manual_login(self) -> str:
        """Generate the manual login URL for the Domo instance."""
        return f"https://{self.domo_instance}.domo.com/auth/index?domoManualLogin=true"

    @abstractmethod
    def _domo_auth_header(self) -> dict:
        """Return Domo-specific auth header (or {} if no token). Never raises."""
        raise NotImplementedError("Subclasses must implement _domo_auth_header.")

    @property
    @abstractmethod
    def auth_header(self) -> dict:
        """Generate authentication headers for API requests."""
        raise NotImplementedError("Subclasses must implement auth_header.")

    @abstractmethod
    async def get_auth_token(
        self,
        **context_kwargs,
    ) -> str | ResponseGetData:
        """Retrieve or generate an authentication token."""
        raise NotImplementedError("Subclasses must implement get_auth_token.")

    @log_call(
        level_name="auth",
        config=LogDecoratorConfig(
            entity_extractor=DomoEntityExtractor(),
            result_processor=DomoEntityResultProcessor(),
        ),
        color="cyan",
    )
    async def who_am_i(
        self,
        **context_kwargs,
    ) -> ResponseGetData:
        """Perform an API call to identify the user associated with the token."""
        from ..routes import auth as auth_routes

        res = await auth_routes.who_am_i(
            auth=self,
            parent_class=self.__class__.__name__,
            **context_kwargs,
        )

        if res.is_success:
            self.is_valid_token = True

        if res.response and isinstance(res.response, dict):
            self.user_id = res.response.get("id")

        return res

    @log_call(
        level_name="auth",
        config=LogDecoratorConfig(
            entity_extractor=DomoEntityExtractor(),
            result_processor=DomoEntityResultProcessor(),
        ),
    )
    async def elevate_otp(
        self,
        one_time_password: str,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 2,
    ) -> ResponseGetData:
        """Elevate the authentication to include OTP (One-Time Password) if required."""
        if session is None:
            async with httpx.AsyncClient() as client_session:
                from ..routes import auth as auth_routes

                return await auth_routes.elevate_user_otp(
                    auth=self,
                    debug_api=debug_api,
                    session=client_session,
                    one_time_password=one_time_password,
                    debug_num_stacks_to_drop=debug_num_stacks_to_drop,
                )
        from ..routes import auth as auth_routes

        return await auth_routes.elevate_user_otp(
            auth=self,
            debug_api=debug_api,
            session=session,
            one_time_password=one_time_password,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
        )

    async def print_is_token(
        self,
        token_name: str | None = None,
        **context_kwargs,
    ) -> bool:
        """Print token status and return True if token is valid, otherwise False."""
        self.token_name = token_name or self.token_name

        if not self.token:
            await self.get_auth_token(**context_kwargs)

        if not self.is_valid_token:
            await self.who_am_i(**context_kwargs)

        if not self.is_valid_token:
            await logger.warning(
                f"🚧 failed to retrieve {self.token_name} token from {self.domo_instance}"
            )
            return False

        await logger.info(
            f"🎉 {self.token_name} token retrieved from {self.domo_instance} ⚙️"
        )
        return True

    def clear_cache(self) -> None:
        """Clear all HTTP caches for this auth instance."""
        if hasattr(self, "_cached_session") and self._cached_session:
            transport = getattr(self._cached_session, "_transport", None)
            if transport and hasattr(transport, "clear_cache"):
                transport.clear_cache()

    def cache_stats(self) -> dict:
        """Get HTTP cache statistics."""
        if hasattr(self, "_cached_session") and self._cached_session:
            transport = getattr(self._cached_session, "_transport", None)
            if transport and hasattr(transport, "get_stats"):
                return transport.get_stats()

        return {
            "request_cache": {
                "total_entries": 0,
                "hits": 0,
                "misses": 0,
                "hit_rate": 0.0,
            },
            "collection_cache": {
                "total_entries": 0,
                "hits": 0,
                "misses": 0,
                "hit_rate": 0.0,
            },
        }

    async def invalidate_cache(self, url_pattern: str) -> None:
        """Manually invalidate cache entries matching URL pattern."""
        if hasattr(self, "_cached_session") and self._cached_session:
            transport = getattr(self._cached_session, "_transport", None)
            if transport and hasattr(transport, "_invalidate_by_url"):
                await transport._invalidate_by_url(url_pattern)

    def set_cache_strategy(self, strategy) -> None:
        """Change cache invalidation strategy."""
        if hasattr(self, "_cached_session") and self._cached_session:
            transport = getattr(self._cached_session, "_transport", None)
            if transport and hasattr(transport, "invalidator"):
                transport.invalidator.strategy = strategy
