"""Types shared by the auth core and its providers (a leaf module, so neither imports the other's layer)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from domolibrary.auth import base as dmda_base

__all__ = ["AuthMethod", "AuthProvider", "AuthResult"]


class AuthMethod(Enum):
    """Enum identifying authentication methods."""

    CODEENGINE = "codeengine"
    ONEPASSWORD = "onepassword"  # pragma: allowlist secret
    ENVIRONMENT = "environment"
    CUSTOM = "custom"


@dataclass
class AuthResult:
    """
    Result of authentication with metadata about how it was obtained.

    Attributes:
        auth: The authenticated DomoAuth instance
        method: Which authentication method succeeded
        details: Additional metadata (e.g., instance, account name, provider name)
    """

    auth: dmda_base.DomoAuth
    method: AuthMethod
    details: dict[str, Any]

    def __str__(self):
        return f"AuthResult(method={self.method.value}, instance={self.details.get('instance')})"


class AuthProvider(Protocol):
    """
    Protocol for implementing custom auth providers.

    Any class implementing this protocol can be used as an auth provider.
    Must have a `method` attribute and implement `try_auth` method.

    Example:
        class CustomAuthProvider:
            def __init__(self):
                self.method = AuthMethod.CUSTOM

            async def try_auth(self, **kwargs) -> dmda.DomoAuth | None:
                # Your custom logic
                return auth or None
    """

    method: AuthMethod

    async def try_auth(self, **kwargs) -> dmda_base.DomoAuth | None:
        """
        Attempt authentication. Return None if this method unavailable or fails.

        Args:
            **kwargs: Provider-specific arguments

        Returns:
            DomoAuth instance if successful, None otherwise
        """
        ...
