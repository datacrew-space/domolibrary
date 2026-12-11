"""Domo-specific account configurations."""

import contextlib
import json
from dataclasses import dataclass, field

from ._base import DomoAccount_Config
from ._registry import register_account_config

__all__ = [
    "DomoAccount_Config_AbstractCredential",
    "DomoAccount_Config_DatasetCopy",
    "DomoAccount_Config_DomoAccessToken",
    "DomoAccount_Config_Governance",
]


@register_account_config("abstract-credential-store")
@dataclass
class DomoAccount_Config_AbstractCredential(DomoAccount_Config):
    """Abstract credential store — stores arbitrary key-value credentials.

    The Domo API expects the ``credentials`` field as a JSON **string**,
    not a dict.  This class handles the serialization/deserialization
    transparently so callers can work with a plain Python dict.
    """

    credentials: dict = None
    data_provider_type: str = "abstract-credential-store"
    is_oauth: bool = False

    _fields_for_serialization: list = field(
        default_factory=lambda: ["credentials"],
        repr=False,
        init=False,
    )

    @classmethod
    def from_dict(cls, obj, parent=None, **kwargs):
        """Parse the API response, converting credentials string to dict."""
        raw_creds = obj.get("credentials")
        if isinstance(raw_creds, str):
            # keep as-is if not parseable (e.g. masked)
            with contextlib.suppress(json.JSONDecodeError, TypeError):
                raw_creds = json.loads(raw_creds)

        return cls(
            parent=parent,
            raw=obj,
            credentials=raw_creds,
            **{
                k: v
                for k, v in kwargs.items()
                if k not in ["credentials", "raw", "parent"]
            },
        )

    def to_dict(self, **kwargs) -> dict:
        """Serialize to API format — credentials as JSON string."""
        result = {"allowExternalUse": self.allow_external_use}
        if self.credentials is not None:
            result["credentials"] = json.dumps(self.credentials)
        return result


@register_account_config("dataset-copy")
@dataclass
class DomoAccount_Config_DatasetCopy(DomoAccount_Config):
    data_provider_type: str = "dataset-copy"
    is_oauth: bool = False

    domo_instance: str = None
    access_token: str = field(repr=False, default=None)  # pragma: allowlist secret

    _field_map: dict = field(
        default_factory=lambda: {
            "instance": "domo_instance",
            "accessToken": "access_token",
        },
        repr=False,
        init=False,
    )

    _fields_for_serialization: list[str] = field(
        default_factory=lambda: ["domo_instance", "access_token"]
    )


@register_account_config("domo-access-token")
@dataclass
class DomoAccount_Config_DomoAccessToken(DomoAccount_Config):
    data_provider_type: str = "domo-access-token"
    is_oauth: bool = False

    domo_access_token: str = field(repr=False, default=None)
    username: str = None
    password: str = field(repr=False, default=None)

    _fields_for_serialization: list[str] = field(
        default_factory=lambda: ["domo_access_token", "username", "password"]
    )


@register_account_config("domo-governance-d14c2fef-49a8-4898-8ddd-f64998005600")
@dataclass
class DomoAccount_Config_Governance(DomoAccount_Config):
    is_oauth: bool = False
    data_provider_type: str = "domo-governance-d14c2fef-49a8-4898-8ddd-f64998005600"

    domo_instance: str = None
    access_token: str = field(repr=False, default=None)

    _field_map: dict = field(
        default_factory=lambda: {
            "apikey": "access_token",  # pragma: allowlist secret
            "customer": "domo_instance",
        },
        repr=False,
        init=False,
    )

    _fields_for_serialization: list[str] = field(
        default_factory=lambda: ["access_token", "domo_instance"]
    )
