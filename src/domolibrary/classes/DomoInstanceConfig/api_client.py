__all__ = [
    "ApiClient",
    "ApiClient_CRUD_Error",
    "ApiClient_GET_Error",
    "SearchApiClientNotFoundError",
]

import contextlib
import datetime as dt
from dataclasses import dataclass, field
from typing import Any

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity, DomoManager
from ...base.exceptions import DomoError
from ...client import response as rgd
from ...client.context import RouteContext
from ...routes.instance_config.api_client import (
    ApiClient_ScopeEnum,
    create_api_client,
    get_api_clients,
    get_client_by_id,
    revoke_api_client,
)
from ...routes.instance_config.exceptions import (
    ApiClient_CRUD_Error,
    ApiClient_GET_Error,
    SearchApiClientNotFoundError,
)
from ...utils import chunk_execution as dmce
from ...utils.logging.colored_logger import get_colored_logger
from ..DomoUser import DomoUser

logger = get_colored_logger()


@dataclass(eq=False)
class ApiClient(DomoEntity):
    id: str
    raw: dict = field(repr=False)
    name: str = ""
    client_id: str = ""  # will be masked in UI
    client_secret: str = ""
    owner: DomoUser | None = None

    # authorization_grant_types: list[str] # no longer part of API 6/10/2025

    scopes: list[ApiClient_ScopeEnum] = field(default_factory=list)
    description: str | None = None

    @property
    def display_url(self) -> str:
        return f"https://{self.auth.domo_instance}.domo.com/admin/api-clients"

    @staticmethod
    async def get_user_by_id(user_id: str, auth: DomoAuth) -> DomoUser | bool | None:
        try:
            return await DomoUser.get_by_id(auth=auth, id=user_id)
        except DomoError:
            return False

    @property
    def is_valid(self) -> bool:
        return bool(self.owner)

    @classmethod
    def from_dict(cls, auth: DomoAuth, obj: dict[str, Any]):
        return cls(
            auth=auth,
            id=obj["id"],
            raw=obj,
            name=obj["name"],
            client_id=obj["clientId"],
            owner=obj.get("owner"),  # type: ignore
            # authorization_grant_types=obj["authorizedGrantTypes"],
            scopes=[ApiClient_ScopeEnum[sc.upper()] for sc in obj["scopes"]],
            description=obj.get("description"),
        )

    @classmethod
    async def get_entity_by_id(cls, auth: DomoAuth, entity_id: str, **kwargs):
        """Fetch a API client by ID; delegates to ``get_by_id``."""
        return await cls.get_by_id(auth=auth, id=entity_id, **kwargs)

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        id: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        parent_class: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> "ApiClient":
        """
        Retrieve a specific API client by its ID.

        Args:
            auth: Authentication object containing instance and credentials
            id: Unique identifier for the API client
            session: Optional HTTP client session for connection reuse
            debug_api: Enable detailed API request/response logging
            debug_num_stacks_to_drop: Number of stack frames to omit in debug output
            parent_class: Name of calling class for debugging context
            return_raw: Return raw API response without processing
            context: Optional RouteContext for API call configuration

        Returns:
            ResponseGetData object or ApiClient instance

        Raises:
            ApiClient_GET_Error: If API client retrieval fails
        """

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await get_client_by_id(
            auth=auth,
            client_id=id,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        obj = res.response

        owner = await cls.get_user_by_id(user_id=obj["userId"], auth=auth)
        obj["owner"] = owner

        return cls.from_dict(auth=auth, obj=obj)

    async def revoke(
        self,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        parent_class: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> rgd.ResponseGetData:
        """
        Revoke (delete) this API client.

        Args:
            session: Optional HTTP client session for connection reuse
            debug_api: Enable detailed API request/response logging
            debug_num_stacks_to_drop: Number of stack frames to omit in debug output
            parent_class: Name of calling class for debugging context
            return_raw: Return raw API response without processing
            context: Optional RouteContext for API call configuration

        Returns:
            ResponseGetData object with confirmation message

        Raises:
            ApiClient_RevokeError: If API client revocation fails
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        return await revoke_api_client(
            auth=self.auth,
            client_id=str(self.id),
            return_raw=return_raw,
            context=context,
        )


@dataclass
class ApiClients(DomoManager):
    auth: DomoAuth

    domo_clients: list[ApiClient] = field(default_factory=list)

    invalid_clients: list[ApiClient] = field(default_factory=list)

    parent: Any = None

    @classmethod
    def from_parent(cls, auth: DomoAuth, parent: Any):  # DomoUser
        return cls(auth=auth, parent=parent)

    async def get(
        self,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        parent_class: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[ApiClient] | rgd.ResponseGetData:
        """
        Retrieve all API clients for the authenticated instance.

        Args:
            session: Optional HTTP client session for connection reuse
            debug_api: Enable detailed API request/response logging
            debug_num_stacks_to_drop: Number of stack frames to omit in debug output
            parent_class: Name of calling class for debugging context
            return_raw: Return raw API response without processing
            context: Optional RouteContext for API call configuration

        Returns:
            ResponseGetData object or list of ApiClient instances

        Raises:
            ApiClient_GET_Error: If API client retrieval fails
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await get_api_clients(
            auth=self.auth,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        self.domo_clients = await dmce.gather_with_concurrency(
            *[
                ApiClient.get_by_id(auth=self.auth, id=obj["id"], context=context)
                for obj in res.response
            ],
            n=10,
        )

        if self.parent:
            self.domo_clients = [
                client for client in self.domo_clients if client.owner == self.parent
            ]

        self.invalid_clients = [
            client for client in self.domo_clients if not client.is_valid
        ]

        return self.domo_clients

    async def get_by_name(
        self,
        client_name: str,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        parent_class: str | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ApiClient:
        """
        Retrieve an API client by its name.

        Args:
            client_name: Name of the API client to find
            session: Optional HTTP client session for connection reuse
            debug_api: Enable detailed API request/response logging
            debug_num_stacks_to_drop: Number of stack frames to omit in debug output
            parent_class: Name of calling class for debugging context
            context: Optional RouteContext for API call configuration

        Returns:
            ApiClient instance matching the specified name

        Raises:
            SearchApiClient_NotFound: If no client with the specified name is found
            ApiClient_GET_Error: If API client retrieval fails
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop + 1,
            **context_kwargs,
        )

        await self.get(
            context=context,
        )

        domo_client = next(
            (
                _domo_client
                for _domo_client in self.domo_clients
                if _domo_client.name == client_name
            ),
            None,
        )

        if not domo_client:
            raise SearchApiClientNotFoundError(
                search_criteria=f"client name: {client_name}"
            )

        return domo_client

    async def create_for_authorized_user(
        self,
        client_name: str,
        client_description: str = f"created via DL {dt.date.today()}",
        scope: list[ApiClient_ScopeEnum] | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        parent_class: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ApiClient:
        """
        Create a new API client for the authenticated user.

        Args:
            client_name: Name for the new API client
            client_description: Optional description for the API client
            scope: list of ApiClient_ScopeEnum values, defaults to [data, audit]
            session: Optional HTTP client session for connection reuse
            debug_api: Enable detailed API request/response logging
            debug_num_stacks_to_drop: Number of stack frames to omit in debug output
            parent_class: Name of calling class for debugging context
            return_raw: Return raw API response without processing
            context: Optional RouteContext for API call configuration

        Returns:
            ResponseGetData object or ApiClient instance with credentials

        Raises:
            ApiClient_CRUD_Error: If API client creation fails
            SearchApiClient_NotFound: If created client cannot be retrieved
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await create_api_client(
            auth=self.auth,
            client_name=client_name,
            client_description=client_description,
            scope=scope,
            return_raw=return_raw,
            context=context,
        )

        if return_raw:
            return res

        domo_client = await self.get_by_name(
            client_name=client_name,
            context=context,
        )
        domo_client.client_id = res.response["client_id"]
        domo_client.client_secret = res.response["client_secret"]

        return domo_client

    async def upsert_client(
        self,
        client_name: str,
        client_description: str | None = None,
        scope: list[ApiClient_ScopeEnum] | None = None,
        is_regenerate: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        parent_class: str | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ApiClient:
        """
        Create or update an API client (upsert operation).

        Args:
            client_name: Name of the API client to create or update
            client_description: Optional description for the API client
            scope: list of ApiClient_ScopeEnum values, defaults to [data, audit]
            is_regenerate: If True, revoke existing client and create new one
            session: Optional HTTP client session for connection reuse
            debug_api: Enable detailed API request/response logging
            debug_num_stacks_to_drop: Number of stack frames to omit in debug output
            parent_class: Name of calling class for debugging context
            context: Optional RouteContext for API call configuration

        Returns:
            ApiClient instance (existing or newly created)

        Raises:
            ApiClient_CRUD_Error: If API client creation or revocation fails
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        domo_client = None

        with contextlib.suppress(SearchApiClientNotFoundError):
            domo_client = await self.get_by_name(
                client_name=client_name,
                context=context,
            )

        if domo_client:
            if not is_regenerate:
                await logger.info(f"Using existing API client: {client_name}")
                return domo_client

            await logger.info(f"Revoking and recreating API client: {client_name}")
            await domo_client.revoke(
                context=context,
            )
        else:
            await logger.info(f"Creating new API client: {client_name}")

        return await self.create_for_authorized_user(
            client_name=client_name,
            client_description=client_description or "",
            scope=scope,
            context=context,
        )
