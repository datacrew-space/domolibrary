"""
Core authentication types and orchestration logic.

This module defines the core types and main orchestration function for the
authentication provider system.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

import domolibrary.auth as dmda
from domolibrary.utils.logging import get_colored_logger

logger = get_colored_logger()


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

    auth: dmda.DomoAuth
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

    async def try_auth(self, **kwargs) -> dmda.DomoAuth | None:
        """
        Attempt authentication. Return None if this method unavailable or fails.

        Args:
            **kwargs: Provider-specific arguments

        Returns:
            DomoAuth instance if successful, None otherwise
        """
        ...


async def get_auth_with_providers(
    providers: list[AuthProvider] | None = None, **auth_kwargs
) -> AuthResult:
    """
    Try authentication providers in order until one succeeds.

    Args:
        providers: Ordered list of auth providers to try. If None, uses default set.
        **auth_kwargs: Arguments passed to each provider's try_auth method

    Returns:
        AuthResult with successful auth and metadata

    Raises:
        ValueError: If all providers fail

    Example:
        # Use default providers
        result = await get_auth_with_providers(target_instance="my-instance")
        print(f"Authenticated via {result.method.value}")

        # Custom provider order
        from domolibrary.integrations.auth import (
            EnvironmentAuthProvider,
            OnePasswordAuthProvider
        )

        providers = [MyCustomProvider(), EnvironmentAuthProvider()]
        result = await get_auth_with_providers(
            providers=providers,
            target_instance="my-instance"
        )
    """
    # Resolve environment defaults
    auth_kwargs.setdefault("target_instance", os.environ.get("DOMO_INSTANCE"))
    auth_kwargs.setdefault("vault_id", os.environ.get("OP_VAULT_ID"))
    auth_kwargs.setdefault("sudo_package_id", os.environ.get("SUDO_PACKAGE_ID"))
    auth_kwargs.setdefault(
        "sudo_package_version", os.environ.get("SUDO_PACKAGE_VERSION")
    )

    # Default provider order - import here to avoid circular imports
    if providers is None:
        from .providers import (
            CodeEngineAuthProvider,
            EnvironmentAuthProvider,
            OnePasswordAuthProvider,
        )

        # If config_auth is provided, prioritize CodeEngine and skip Environment
        # (since we already have auth for sudo operations)
        if auth_kwargs.get("config_auth"):
            providers = [
                CodeEngineAuthProvider(),
                OnePasswordAuthProvider(),
            ]
        else:
            providers = [
                OnePasswordAuthProvider(),
                EnvironmentAuthProvider(),
            ]

    await logger.info(
        f"Attempting authentication for {auth_kwargs.get('target_instance', 'unspecified instance')} "
        f"with {len(providers)} provider(s)"
    )

    for provider in providers:
        await logger.debug(f"Trying {provider.method.value} auth provider")
        auth = await provider.try_auth(**auth_kwargs)

        if auth:
            result = AuthResult(
                auth=auth,
                method=provider.method,
                details={
                    "instance": auth_kwargs.get("target_instance"),
                    "provider": provider.__class__.__name__,
                    "account_name": auth_kwargs.get("account_name"),
                },
            )
            await logger.info(
                f"Successfully authenticated via {provider.method.value} "
                f"for {auth_kwargs.get('target_instance')}"
            )
            return result

    tried_methods = [p.method.value for p in providers]
    await logger.error(f"All authentication providers failed. Tried: {tried_methods}")
    raise ValueError(
        f"All {len(providers)} authentication providers failed. Tried: {tried_methods}"
    )


__all__ = [
    "AuthMethod",
    "AuthProvider",
    "AuthResult",
    "get_auth_with_providers",
]
