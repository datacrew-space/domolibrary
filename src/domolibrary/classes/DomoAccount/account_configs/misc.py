"""Miscellaneous provider-specific account configurations.

Covers providers that are present in the wild but not yet in aws/domo/snowflake:
- json5        — API-key authenticated REST/JSON connector
- bls          — Bureau of Labor Statistics public data (no credentials)
- salesforce   — OAuth (Salesforce CRM)
- squareup     — OAuth (Square payments)
- google-sheets — OAuth (Google Sheets)
- domo-to-salesforce-2 — OAuth (Domo → Salesforce write-back)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ._base import DomoAccount_Config
from ._registry import register_account_config

__all__ = [
    "DomoAccount_Config_Bls",
    "DomoAccount_Config_DomoToSalesforce2",
    "DomoAccount_Config_GoogleSheets",
    "DomoAccount_Config_Json5",
    "DomoAccount_Config_OAuthBase",
    "DomoAccount_Config_Salesforce",
    "DomoAccount_Config_Squareup",
]


# ============================================================================
# OAuth stub base
# ============================================================================


@dataclass
class DomoAccount_Config_OAuthBase(DomoAccount_Config):
    """Base for OAuth connector accounts that return null from the config API.

    `from_dict` is safe to call with obj=None (OAuth connectors have no
    retrievable credential fields).  `to_dict` returns {} so callers that
    check `config.to_dict() != {}` skip the missing-key test.
    """

    data_provider_type: str = ""
    is_oauth: bool = True

    @classmethod
    def from_dict(
        cls,
        obj: dict[str, Any] | None = None,
        parent: Any = None,
        **kwargs,
    ) -> DomoAccount_Config_OAuthBase:
        return cls(
            parent=parent,
            raw=None,
            **{k: v for k, v in kwargs.items() if k not in ("raw", "parent")},
        )

    def to_dict(self, **kwargs) -> dict:
        return {}


# ============================================================================
# OAuth connector registrations
# ============================================================================


@register_account_config("salesforce")
@dataclass
class DomoAccount_Config_Salesforce(DomoAccount_Config_OAuthBase):
    """Salesforce CRM — OAuth, no credential fields exposed via config API."""

    data_provider_type: str = "salesforce"


@register_account_config("squareup")
@dataclass
class DomoAccount_Config_Squareup(DomoAccount_Config_OAuthBase):
    """Square (Squareup) payments — OAuth, no credential fields exposed via config API."""

    data_provider_type: str = "squareup"


@register_account_config("google-sheets")
@dataclass
class DomoAccount_Config_GoogleSheets(DomoAccount_Config_OAuthBase):
    """Google Sheets — OAuth, no credential fields exposed via config API."""

    data_provider_type: str = "google-sheets"


@register_account_config("domo-to-salesforce-2")
@dataclass
class DomoAccount_Config_DomoToSalesforce2(DomoAccount_Config_OAuthBase):
    """Domo → Salesforce write-back (v2) — OAuth, no credential fields exposed via config API."""

    data_provider_type: str = "domo-to-salesforce-2"


# ============================================================================
# API-key connector: json5
# ============================================================================


@register_account_config("json5")
@dataclass
class DomoAccount_Config_Json5(DomoAccount_Config):
    """JSON5 REST/JSON connector authenticated with an API key.

    Fields reverse-engineered from live API response:
        apiKey        → api_key
        name          — header name (e.g. "x-domo-developer-token")
        apiType       → api_type  (e.g. "header")
        authentication — auth scheme (e.g. "apiKey")
    """

    data_provider_type: str = "json5"
    is_oauth: bool = False

    api_key: str = field(repr=False, default=None)
    name: str = None
    api_type: str = None
    authentication: str = None

    _field_map: dict = field(
        default_factory=lambda: {
            "apiKey": "api_key",  # pragma: allowlist secret
            "apiType": "api_type",
        },
        repr=False,
        init=False,
    )

    _fields_for_serialization: list[str] = field(
        default_factory=lambda: ["api_key", "name", "api_type", "authentication"],
        repr=False,
        init=False,
    )


# ============================================================================
# Public API connector: bls (Bureau of Labor Statistics)
# ============================================================================


@register_account_config("bls")
@dataclass
class DomoAccount_Config_Bls(DomoAccount_Config):
    """Bureau of Labor Statistics — public data API, no credentials required.

    The live API response only contains ``allowExternalUse``.
    """

    data_provider_type: str = "bls"
    is_oauth: bool = False

    _fields_for_serialization: list[str] = field(
        default_factory=list,
        repr=False,
        init=False,
    )
