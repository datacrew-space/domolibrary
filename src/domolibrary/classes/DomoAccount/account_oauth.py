__all__ = [
    "AccountNoMatchError",
    "Account_CRUD_Error",
    "Account_Config_Error",
    # Route exceptions
    "Account_GET_Error",
    "DomoAccountOAuth_Config_JiraOnPremOauth",
    "DomoAccountOAuth_Config_SnowflakeOauth",
    "DomoAccount_OAuth",
    "OAuthConfig",
]

from dataclasses import dataclass
from enum import Enum
from typing import Any

import httpx

from ...auth.base import DomoAuth
from ...base.base import DomoEnumMixin
from ...base.exceptions import DomoError
from ...client.context import RouteContext
from ...routes.account import access as account_routes_access
from ...routes.account import config as account_routes_config
from ...routes.account import core as account_routes_core
from ...routes.account import crud as account_routes_crud
from ...routes.account import oauth as account_routes_oauth
from ...routes.account.access import AccountAccess, generate_share_account_v2_payload
from ...routes.account.exceptions import (
    Account_Config_Error,
    Account_CRUD_Error,
    Account_GET_Error,
    AccountNoMatchError,
)
from ...utils.logging.colored_logger import get_colored_logger

# Import base account module directly to avoid package-level circular imports
from .account_default import DomoAccount_Default
from .config import DomoAccount_Config

logger = get_colored_logger()


@dataclass
class DomoAccountOAuth_Config_SnowflakeOauth(DomoAccount_Config):
    data_provider_type: str = "snowflake-oauth-config"
    is_oauth: bool = True

    client_id: str = None
    secret: str = None

    @classmethod
    def from_dict(cls, obj: dict[str, Any], parent: Any = None, **kwargs):
        return cls(
            client_id=obj["client-id"],
            secret=obj["client-secret"],
            raw=obj,
            parent=parent,
        )

    def to_dict(self):
        return {"client-id": self.client_id, "client-secret": self.secret}


@dataclass
class DomoAccountOAuth_Config_JiraOnPremOauth(DomoAccount_Config):
    data_provider_type: str = "jira-on-prem-oauth-config"
    is_oauth: bool = True

    client_id: str = None
    secret: str = None

    @classmethod
    def from_dict(cls, obj: dict[str, Any], parent: Any = None):
        return cls(
            client_id=obj["client_id"],
            secret=obj["client_secret"],
            raw=obj,
            parent=parent,
        )

    def to_dict(self):
        return {"client_id": self.client_id, "client_secret": self.secret}


class OAuthConfig(DomoEnumMixin, Enum):
    snowflake_oauth_config = DomoAccountOAuth_Config_SnowflakeOauth

    jira_on_prem_oauth_config = DomoAccountOAuth_Config_JiraOnPremOauth

    default = None


@dataclass
class DomoAccount_OAuth(DomoAccount_Default):
    async def _get_config(
        self,
        session=None,
        return_raw: bool = False,
        debug_api: bool | None = None,
        debug_num_stacks_to_drop=2,
        is_suppress_no_config: bool = True,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Retrieve OAuth account configuration.

        Internal method to fetch and parse OAuth account configuration.
        Can be used to suppress cases where the config is not defined, either
        because the account_config is OAuth and not stored in Domo, OR because
        the AccountConfig class doesn't cover the data_type.

        Args:
            session: HTTP client session (optional)
            return_raw: Return raw response without processing
            debug_api: Enable API debugging
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            is_suppress_no_config: Suppress errors when config is not defined
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            DomoAccount_Config: OAuth account configuration object

        Raises:
            Account_Config_Error: If configuration retrieval or parsing fails
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        if not self.data_provider_type:
            try:
                res = await account_routes_core.get_account_by_id(
                    auth=self.auth,
                    account_id=self.id,
                    context=context,
                )

                self.data_provider_type = res.response["dataProviderType"]

            except DomoError as e:
                await logger.warning(
                    f"Suppressed error while getting account by id: {e}"
                )

                if not is_suppress_no_config:
                    raise

        try:
            res = await account_routes_config.get_oauth_account_config(
                auth=self.auth,
                account_id=self.id,
                data_provider_type=self.data_provider_type,
                context=context,
            )

            if return_raw:
                return res

        except DomoError as e:
            await logger.warning(
                f"Suppressed error while getting oauth account config: {e}"
            )

            if not is_suppress_no_config:
                raise

            return None

        config: DomoAccount_Config = OAuthConfig(self.data_provider_type).value

        self.Config = config.from_dict(obj=res.response, parent=self)

        return self.Config

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        account_id: int,
        is_suppress_no_config: bool = True,
        session: httpx.AsyncClient = None,
        return_raw: bool = False,
        debug_api: bool = False,
        debug_num_stacks_to_drop=2,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Retrieve OAuth account metadata and attempt to retrieve configuration.

        Args:
            auth: Authentication object for API requests
            account_id: ID of the OAuth account to retrieve
            is_suppress_no_config: Suppress errors when config is not defined
            session: HTTP client session (optional)
            return_raw: Return raw response without processing
            debug_api: Enable API debugging
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            DomoAccount_OAuth: OAuth account instance with configuration

        Raises:
            AccountNoMatchError: If OAuth account is not found
            Account_GET_Error: If OAuth account retrieval fails
            Account_Config_Error: If configuration retrieval fails
        """

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await account_routes_oauth.get_oauth_account_by_id(
            auth=auth,
            account_id=account_id,
            context=context,
        )

        if return_raw:
            return res

        acc = cls.from_dict(
            obj=res.response,
            auth=auth,
            is_admin_summary=False,
            is_use_default_account_class=False,
            new_cls=cls,
        )

        await acc._get_config(
            context=context,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop + 1,
            is_suppress_no_config=is_suppress_no_config,
        )

        return acc

    @classmethod
    async def create(
        cls,
        auth: DomoAuth,
        account_name: str,
        oauth_config: OAuthConfig,
        origin: str = "OAUTH_CONFIGURATION",
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        debug_num_stacks_to_drop=2,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Create a new OAuth account.

        Args:
            auth: Authentication object for API requests
            account_name: Display name for the OAuth account
            oauth_config: OAuth configuration object (OAuthConfig enum member)
            origin: Origin type for the OAuth account (default: "OAUTH_CONFIGURATION")
            debug_api: Enable API debugging
            session: HTTP client session (optional)
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            DomoAccount_OAuth instance with configuration loaded

        Raises:
            Account_CRUD_Error: If account creation fails
        """

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await account_routes_crud.create_oauth_account(
            auth=auth,
            account_name=account_name,
            data_provider_type=oauth_config.data_provider_type,
            origin=origin,
            config=oauth_config.to_dict(),
            context=context,
        )

        return await cls.get_by_id(
            auth=auth,
            account_id=res.response["id"],
            context=context,
        )

    async def delete(
        self,
        debug_api: bool = False,
        debug_num_stacks_to_drop=2,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Delete this OAuth account.

        Args:
            debug_api: Enable API debugging
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            session: HTTP client session (optional)
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            ResponseGetData object confirming deletion

        Raises:
            Account_CRUD_Error: If account deletion fails
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        return await account_routes_crud.delete_oauth_account(
            auth=self.auth,
            account_id=self.id,
            context=context,
        )

    async def update_name(
        self,
        account_name: str,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Update the name of this OAuth account.

        Args:
            account_name: New display name for the account
            debug_api: Enable API debugging
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            session: HTTP client session (optional)
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            Self (DomoAccount_OAuth) with updated name

        Raises:
            Account_CRUD_Error: If name update fails
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        await account_routes_crud.update_oauth_account_name(
            auth=self.auth,
            account_id=self.id,
            account_name=account_name,
            context=context,
        )

        self.name = account_name
        return self

    async def update_config(
        self,
        oauth_config: OAuthConfig = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop=2,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Update the configuration of this OAuth account.

        Args:
            oauth_config: New OAuth configuration (defaults to current config if None)
            debug_api: Enable API debugging
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            session: HTTP client session (optional)
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            Self (DomoAccount_OAuth) with updated configuration

        Raises:
            Account_Config_Error: If configuration update fails
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        await account_routes_config.update_oauth_account_config(
            auth=self.auth,
            account_id=self.id,
            config_body=oauth_config.to_dict() or self.Config.to_dict(),
            data_provider_type=self.data_provider_type,
            context=context,
        )

        self.Config = oauth_config

        return self

    async def share(
        self,
        user_id: int | None = None,
        group_id: int | None = None,
        access_level: AccountAccess | str | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Share this OAuth account with a user or group.

        Args:
            user_id: User ID to share with (mutually exclusive with group_id)
            group_id: Group ID to share with (mutually exclusive with user_id)
            access_level: Access level (AccountAccess enum)
            session: HTTP client session (optional)
            debug_api: Enable API debugging
            return_raw: Return raw response without processing
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            ResponseGetData if return_raw=True, else the updated account

        Raises:
            ValueError: If neither user_id nor group_id is provided
            AccountSharing_Error: If the sharing request fails

        Example:
            >>> from domolibrary.routes.account.access import AccountAccess
            >>> account = await DomoAccount_OAuth.get_by_id(auth=auth, account_id=123)
            >>> await account.share(
            ...     user_id=456,
            ...     access_level=AccountAccess.CAN_EDIT
            ... )
        """
        if not user_id and not group_id:
            raise ValueError("Must provide either user_id or group_id")

        # Same defect as DomoAccount.share: this imported
        # `ShareAccount_AccessLevel` (no such name) and called
        # `.generate_payload()` (defined nowhere). OAuth sharing is v2-only, so
        # it uses the v2 builder directly.
        if not access_level:
            access_level = AccountAccess.CAN_VIEW

        if isinstance(access_level, str):
            access_level = AccountAccess.get(access_level)

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        share_payload = generate_share_account_v2_payload(
            access_level=access_level,
            user_id=user_id,
            group_id=group_id,
        )

        res = await account_routes_access.share_oauth_account(
            auth=self.auth,
            account_id=self.id,
            share_payload=share_payload,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        return self
