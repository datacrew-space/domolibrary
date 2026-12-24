"""Read a secret by name through a secrets provider.

A secrets provider is any function that takes a secret name and returns its value or
``None``. ``get_secret`` is the one call scripts make; which provider answers is chosen
by an explicit argument, else the ``DOMOLIBRARY_SECRETS_PROVIDER`` setting, else
``env_provider``. Secret values are never logged.
"""

import functools
import importlib
import os
from collections.abc import Callable
from contextvars import ContextVar
from pathlib import Path

from dotenv import dotenv_values

from ..base.exceptions import AuthError
from ..utils.logging.colored_logger import get_colored_logger

__all__ = [
    "PROVIDER_SETTING",
    "RecursiveSecretsProviderError",
    "SecretNotFoundError",
    "SecretsProvider",
    "env_provider",
    "get_secret",
]

logger = get_colored_logger()

SecretsProvider = Callable[[str], str | None]
"""Takes a secret name, returns its value or ``None`` when it has none."""

PROVIDER_SETTING = "DOMOLIBRARY_SECRETS_PROVIDER"
"""Setting naming the configured provider as ``package.module:function``."""

_configured_provider_running: ContextVar[str | None] = ContextVar(
    "_configured_provider_running", default=None
)
"""The configured provider's dotted path while it runs; guards against re-entry."""


class SecretNotFoundError(AuthError):
    """The secrets provider has no value for the requested secret name."""

    def __init__(self, secret_name: str, provider_name: str):
        self.secret_name = secret_name
        self.provider_name = provider_name
        super().__init__(
            message=(
                f"secret {secret_name!r} not found by secrets provider "
                f"{provider_name!r}. Configure a secrets provider, or set it in the environment."
            )
        )


class RecursiveSecretsProviderError(AuthError):
    """The configured secrets provider called ``get_secret`` without a provider.

    That call would resolve the configured provider again and never return. A provider
    that needs a secret of its own passes an explicit ``provider=``.
    """

    def __init__(self, provider_name: str):
        self.provider_name = provider_name
        super().__init__(
            message=(
                f"{PROVIDER_SETTING}={provider_name!r} called get_secret() without "
                "provider=, which resolves the same provider again. Pass an explicit "
                "provider= from inside a secrets provider."
            )
        )


def _provider_name(provider: SecretsProvider) -> str:
    """A provider's ``module:qualname``, built only from names.

    Never ``repr(provider)``: a ``functools.partial`` over a dict, or a callable object,
    renders the secrets it holds.
    """
    while isinstance(provider, functools.partial):
        provider = provider.func
    if not hasattr(provider, "__qualname__"):
        provider = type(provider)
    module = getattr(provider, "__module__", None)
    qualname = provider.__qualname__
    return f"{module}:{qualname}" if module else qualname


def _repo_root(start: Path) -> Path:
    """Nearest ancestor of ``start`` (inclusive) holding ``.git``; ``start`` if none."""
    for directory in (start, *start.parents):
        if (directory / ".git").exists():
            return directory
    return start


def env_provider(name: str) -> str | None:
    """The default secrets provider: process environment, then the repo-root ``.env``.

    The repo root is the nearest ancestor of the working directory that holds ``.git``
    (the working directory itself when there is none). The ``.env`` is read, not loaded:
    ``os.environ`` is never modified, and a non-empty value in the environment wins; an
    empty one counts as missing and falls through to ``.env``.
    """
    if value := os.environ.get(name):
        return value
    dotenv_path = _repo_root(Path.cwd()) / ".env"
    if not dotenv_path.is_file():
        return None
    return dotenv_values(dotenv_path).get(name)


def _load_configured_provider(dotted_path: str) -> SecretsProvider:
    module_name, sep, attr_name = dotted_path.partition(":")
    if not (sep and module_name and attr_name):
        raise ValueError(
            f"{PROVIDER_SETTING}={dotted_path!r} is not a 'package.module:function' path"
        )
    provider = getattr(importlib.import_module(module_name), attr_name)
    if not callable(provider):
        raise TypeError(
            f"{PROVIDER_SETTING}={dotted_path!r} names a {type(provider).__name__}, "
            "not a callable secrets provider"
        )
    return provider


def get_secret(name: str, provider: SecretsProvider | None = None) -> str:
    """Return the secret ``name`` from a secrets provider.

    The provider is, in order: ``provider`` when passed; else the function named by the
    ``DOMOLIBRARY_SECRETS_PROVIDER`` setting (``package.module:function``, read from the
    environment or the repo-root ``.env``); else ``env_provider``.

    Raises:
        SecretNotFoundError: the provider returned ``None`` or an empty string.
        ValueError: ``DOMOLIBRARY_SECRETS_PROVIDER`` is not a ``package.module:function`` path.
        TypeError: ``DOMOLIBRARY_SECRETS_PROVIDER`` names something that is not callable.
        RecursiveSecretsProviderError: the configured provider called ``get_secret``
            without ``provider=``.
    """
    if provider is not None:
        value = provider(name)
        provider_name = _provider_name(provider)
    elif dotted_path := env_provider(PROVIDER_SETTING):
        if outer := _configured_provider_running.get():
            raise RecursiveSecretsProviderError(outer)
        provider_name = dotted_path
        token = _configured_provider_running.set(dotted_path)
        try:
            value = _load_configured_provider(dotted_path)(name)
        finally:
            _configured_provider_running.reset(token)
    else:
        value = env_provider(name)
        provider_name = _provider_name(env_provider)

    if not value:
        raise SecretNotFoundError(name, provider_name)
    logger.debug_sync(f"secret {name!r} read from secrets provider {provider_name!r}")
    return value
