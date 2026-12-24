from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx
from sqlglot import exp, parse_one
from sqlglot.errors import ParseError

from ...auth.base import DomoAuth
from ...base import exceptions as dmde
from ...base.entities import DomoEntity, DomoManager
from ...client.context import RouteContext
from ...routes.datacenter import core as datacenter_routes_core
from ...routes.dataset import core as dataset_routes_core
from ...routes.dataset import stream as stream_routes
from ...utils import chunk_execution as dmce
from ...utils.logging.colored_logger import get_colored_logger
from ..DomoAccount.core import DomoAccount
from ..subentity.schedule import DomoSchedule
from .stream_configs import _default, aws, domo, google, other, snowflake
from .stream_configs._base import _CONFIG_REGISTRY, StreamConfig_Base
from .stream_configs._conformed import CONFORMED_PROPERTIES
from .stream_configs._repr import (
    create_stream_repr,
    get_available_config_keys,
    get_missing_mappings,
)

__all__ = [
    "DomoStream",
    "DomoStreams",
    # Stream Route Exceptions
]

# Importing the platform modules runs their @register_stream_config decorators,
# which fill _CONFIG_REGISTRY before `_get_config_class` looks a provider up.
_PLATFORM_MODULES = (_default, aws, domo, google, other, snowflake)

logger = get_colored_logger()


@dataclass(eq=False)
class DomoStream(DomoEntity):
    """A class for interacting with a Domo Stream (dataset connector)"""

    entity_type: ClassVar[str] = "STREAM"

    id: str
    parent: Any = field(repr=False)  # DomoDataset

    transport_description: str = None
    transport_version: int = None
    update_method: str = None
    data_provider_name: str = None
    data_provider_key: str = None
    account_id: str = None
    account_display_name: str = None
    account_userid: str = None

    configuration_tables: list[str] = field(default_factory=list)
    configuration_query: str | None = None
    _typed_config: StreamConfig_Base | None = field(default=None, repr=False)

    Schedule: DomoSchedule = None  # DomoDataset_Schedule
    Account: Any = field(
        default=None, repr=False
    )  # DomoAccount - set via get_account()

    __serialize_properties__: ClassVar[tuple] = (
        "display_url",
        "sql",
        "database",
        "schema",
        "table",
        "host",
        "port",
        "source_account",
    )

    @property
    def display_url(self):
        """Generate URL to view this stream in the Domo UI"""
        return f"https://{self.auth.domo_instance}.domo.com/datasources/{self.dataset_id}/details/data/table"

    @property
    def typed_config(self):
        """Get typed stream configuration built from raw API config.

        Returns the appropriate typed config class based on data_provider_key
        and the raw configuration list from the API response.
        """
        if self._typed_config is None:
            self._typed_config = self._build_typed_config_from_raw()
            if self._typed_config:
                self._extract_sql_metadata()

        return self._typed_config

    def _build_typed_config_from_raw(self) -> StreamConfig_Base | None:
        """Build typed config from raw API configuration payload."""
        config_dict = self._get_configuration_dict()
        if not config_dict:
            return None

        config_class = self._get_config_class(self.data_provider_key)
        if not config_class:
            return None

        return config_class.from_dict(config_dict, parent=self)

    def _get_configuration_dict(self) -> dict[str, Any]:
        """Convert API configuration list into a flat dict of name/value pairs."""
        raw_config = self.raw.get("configuration") if self.raw else None
        if not raw_config:
            return {}

        if isinstance(raw_config, dict):
            return raw_config

        config_dict: dict[str, Any] = {}
        for item in raw_config:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            if not name:
                continue
            value = item.get("value")
            if value is None:
                continue
            config_dict[name] = value

        return config_dict

    def _get_config_class(
        self, provider_key: str | None
    ) -> type[StreamConfig_Base] | None:
        """Resolve the typed config class for a provider key."""
        if not provider_key:
            return None

        direct = _CONFIG_REGISTRY.get(provider_key)
        if direct:
            return direct

        normalized_key = provider_key.replace("_", "-")
        normalized = _CONFIG_REGISTRY.get(normalized_key)
        if normalized:
            return normalized

        fallback_key = provider_key.replace("-", "_")
        fallback = _CONFIG_REGISTRY.get(fallback_key)
        if fallback:
            return fallback

        return _CONFIG_REGISTRY.get("default")

    def _extract_sql_metadata(self) -> None:
        """Extract SQL query and table names from the typed configuration."""
        self.configuration_query = None
        self.configuration_tables = []

        sql_query = self.sql
        if not sql_query:
            return

        self.configuration_query = sql_query

        try:
            for table in parse_one(sql_query).find_all(exp.Table):
                self.configuration_tables.append(table.name.lower())
        except ParseError:
            self.configuration_tables = []
            return

        self.configuration_tables = sorted(set(self.configuration_tables))

    @property
    def sql(self) -> str | None:
        """Get SQL query from stream configuration (cross-platform).

        Works across providers that use SQL queries:
        - Snowflake (all variants)
        - AWS Athena
        - Amazon Athena High Bandwidth
        - PostgreSQL

        Returns:
            SQL query string or None if not available

        Example:
            >>> stream = await DomoStream.get_by_id(auth, stream_id)
            >>> print(stream.sql)
            "SELECT * FROM my_table"
        """
        # Try standard query property first
        result = self._get_conformed_value("query")
        if result:
            return result

        # Fall back to custom_query for some Snowflake variants
        return self._get_conformed_value("custom_query")

    @property
    def database(self) -> str | None:
        """Get database name from stream configuration (cross-platform).

        Works across database providers:
        - Snowflake (all variants)
        - AWS Athena
        - PostgreSQL

        Returns:
            Database name or None if not available

        Example:
            >>> stream.database
            "SA_PRD"
        """
        return self._get_conformed_value("database")

    @property
    def schema(self) -> str | None:
        """Get schema name from stream configuration (cross-platform).

        Works for providers that support schemas:
        - Snowflake (with keypair auth)
        - PostgreSQL

        Returns:
            Schema name or None if not available

        Example:
            >>> stream.schema
            "PUBLIC"
        """
        return self._get_conformed_value("schema")

    @property
    def warehouse(self) -> str | None:
        """Get warehouse/compute resource from stream configuration.

        Works for Snowflake variants that use compute warehouses.

        Returns:
            Warehouse name or None if not available

        Example:
            >>> stream.warehouse
            "COMPUTE_WH"
        """
        return self._get_conformed_value("warehouse")

    @property
    def table(self) -> str | None:
        """Get table name from stream configuration (cross-platform).

        Works for providers that operate on specific tables:
        - AWS Athena
        - Snowflake Writeback

        Returns:
            Table name or None if not available

        Example:
            >>> stream.table
            "my_table"
        """
        table_name = self._get_conformed_value("table")
        if table_name:
            return table_name

        if self.configuration_tables:
            return self.configuration_tables[0]

        return None

    @property
    def report_id(self) -> str | None:
        """Get report identifier from stream configuration (cross-platform).

        Works for reporting/analytics platforms:
        - Adobe Analytics (report suite ID)
        - Qualtrics (survey ID)

        Returns:
            Report/survey identifier or None if not available

        Example:
            >>> stream.report_id
            "report_suite_12345"
        """
        return self._get_conformed_value("report_id")

    @property
    def spreadsheet(self) -> str | None:
        """Get spreadsheet identifier from stream configuration.

        Works for Google connectors:
        - Google Sheets
        - Google Spreadsheets

        Returns:
            Spreadsheet ID/filename or None if not available

        Example:
            >>> stream.spreadsheet
            "1A2B3C4D5E6F7G8H9I"
        """
        return self._get_conformed_value("spreadsheet")

    @property
    def bucket(self) -> str | None:
        """Get S3 bucket or cloud storage location from stream configuration.

        Works for AWS S3 connectors.

        Returns:
            Bucket name/path or None if not available

        Example:
            >>> stream.bucket
            "my-s3-bucket"
        """
        return self._get_conformed_value("bucket")

    @property
    def dataset_id(self) -> str:
        """Get dataset ID for this stream.

        For Domo-to-Domo dataset copy connectors, returns the source dataset ID.
        For all other streams, returns the parent dataset ID.

        Returns:
            Dataset ID string

        Example:
            >>> stream.dataset_id
            "abc123"
        """
        # Check for dataset-copy connector first
        dataset_copy_id = self._get_conformed_value("dataset_id")
        if dataset_copy_id:
            return dataset_copy_id

        # Return parent dataset ID
        return self.parent.id

    @property
    def file_url(self) -> str | None:
        """Get file URL from stream configuration.

        Works for file-based connectors like Domo CSV.

        Returns:
            File URL or None if not available

        Example:
            >>> stream.file_url
            "https://example.com/data.csv"
        """
        return self._get_conformed_value("file_url")

    @property
    def host(self) -> str | None:
        """Get host/server address from stream configuration.

        Works for database and API connectors:
        - PostgreSQL (database host)
        - SharePoint Online (site URL)

        Returns:
            Host address/URL or None if not available

        Example:
            >>> stream.host
            "mydb.example.com"
        """
        host = self._get_conformed_value("host")
        if host:
            return host

        if self.data_provider_key and "snowflake" in self.data_provider_key:
            return self._get_snowflake_host_from_account()

        return None

    @property
    def source_account(self) -> str | None:
        """Get the source system account identifier for this stream.

        This refers to the external source system's account/tenant identifier
        (e.g., Snowflake account), not the Domo account object.

        Returns:
            Source system account identifier or None if unavailable.

        Example:
            >>> stream.source_account
            "my_snowflake_account"
        """
        account = self._get_account_config_value("account")
        if account:
            return account

        if self.data_provider_key and "snowflake" in self.data_provider_key:
            return self._get_snowflake_account_from_host()

        return None

    @property
    def port(self) -> str | None:
        """Get port number from stream configuration.

        Works for database connectors like PostgreSQL.

        Returns:
            Port number as string or None if not available

        Example:
            >>> stream.port
            "5432"
        """
        port = self._get_conformed_value("port")
        if port:
            return port

        account_port = self._get_account_config_value("port")
        if account_port:
            return str(account_port)

        if self.data_provider_key and "snowflake" in self.data_provider_key:
            return "443"

        return None

    def to_dict(
        self,
        override_fn=None,
        return_snake_case: bool = False,
        *,
        include_configs: bool = True,
    ) -> dict:
        """Serialize stream and related configuration for export/debugging."""
        if override_fn:
            return override_fn(self)

        result = super().to_dict(return_snake_case=return_snake_case)

        if include_configs:
            if self.typed_config:
                key = "typed_config" if return_snake_case else "TypedConfig"
                result[key] = self.typed_config.to_dict(
                    return_snake_case=return_snake_case,
                    for_api=False,
                )

            if self.Account and getattr(self.Account, "Config", None):
                key = "account_config" if return_snake_case else "AccountConfig"
                result[key] = self.Account.Config.to_dict(
                    return_snake_case=return_snake_case
                )

        return result

    def __repr__(self) -> str:
        """Custom repr that includes conformed properties.

        Shows ID, provider, and relevant conformed properties based on
        the stream's data provider type. Only shows properties where
        is_repr=True in CONFORMED_PROPERTIES registry.

        Example:
            >>> stream
            DomoStream(id='123', provider='snowflake', sql='SELECT...', database='SA_PRD')
        """
        return create_stream_repr(self)

    @property
    def _missing_mappings(self) -> list[str]:
        """Get list of conformed properties that don't have mappings for this provider.

        Useful for debugging and understanding which properties are not applicable
        for a given stream's data provider.

        Returns:
            List of property names (where is_repr=True) that don't support this provider

        Example:
            >>> stream.data_provider_key = "google-sheets"
            >>> stream._missing_mappings
            ['query', 'database', 'warehouse']  # SQL properties not supported

            >>> stream.data_provider_key = "snowflake"
            >>> stream._missing_mappings
            ['report_id', 'spreadsheet']  # Analytics properties not supported
        """
        return get_missing_mappings(self)

    @property
    def _available_config_keys(self) -> list[str]:
        """Get list of typed_config keys that are NOT mapped to conformed properties.

        This helps identify gaps in conformed property mappings - keys that exist
        in the typed_config but don't have a corresponding conformed property yet.

        Useful for:
        - Discovering new properties to add to CONFORMED_PROPERTIES
        - Understanding provider-specific configuration options
        - Identifying unmapped configuration parameters

        Returns:
            List of typed_config attribute names not mapped to conformed properties

        Example:
            >>> stream.data_provider_key = "snowflake"
            >>> stream._available_config_keys
            ['role', 'authenticator', 'private_key']
            # These keys exist in config but aren't mapped to conformed properties yet

            >>> # Add missing keys to CONFORMED_PROPERTIES registry
            >>> # Then they'll disappear from _available_config_keys
        """
        return get_available_config_keys(self)

    def __post_init__(self):
        """Post-initialization to extract schedule if present"""
        self.extract_schedule_from_raw()

    def extract_schedule_from_raw(self):
        """Extract schedule from stream configuration if available"""

        if self.raw:
            self.Schedule = DomoSchedule.from_parent(parent=self, obj=self.raw)

        return self.Schedule

    def _get_conformed_value(self, property_name: str) -> str | None:
        """Generic helper to extract conformed property value.

        Uses the CONFORMED_PROPERTIES registry to map semantic property names
        to platform-specific typed_config attributes.

        Args:
            property_name: Name of conformed property (e.g., "query", "database")

        Returns:
            Value from typed_config if available, None otherwise

        Example:
            >>> stream._get_conformed_value("query")
            "SELECT * FROM my_table"
        """
        typed = self.typed_config
        if typed is None:
            return None

        # Get the conformed property definition
        conformed_prop = CONFORMED_PROPERTIES.get(property_name)
        if not conformed_prop:
            return None

        # Get the attribute name for this provider
        attr_name = conformed_prop.get_key_for_provider(self.data_provider_key)
        if not attr_name:
            return None

        # Get the value from typed config
        return getattr(typed, attr_name, None)

    def _get_account_config_value(self, attr_name: str) -> str | None:
        """Get a value from the attached account config if available."""
        if not self.Account or not getattr(self.Account, "Config", None):
            return None

        return getattr(self.Account.Config, attr_name, None)

    def _get_snowflake_host_from_account(self) -> str | None:
        """Derive Snowflake host from account config if present."""
        host = self._get_account_config_value("host")
        if host:
            return host

        account = self._get_account_config_value("account")
        if not account:
            return None

        if "snowflakecomputing.com" in account:
            return account

        return f"{account}.snowflakecomputing.com"

    def _get_snowflake_account_from_host(self) -> str | None:
        """Derive Snowflake account identifier from host name."""
        host = self.host
        if not host or "snowflakecomputing.com" not in host:
            return None

        return host.split(".")[0]

    @classmethod
    def from_parent(cls, parent, stream_id: str | None = None):
        return cls(
            parent=parent,
            id=stream_id or parent.raw.get("streamId"),
            raw=parent.raw,
            auth=parent.auth,
        )

    @classmethod
    def from_dict(cls, auth, obj, parent: Any | None = None, **kwargs):  # DomoDataset
        data_provider = obj.get("dataProvider", {})
        transport = obj.get("transport", {})
        obj.get("dataSource", {})

        account = obj.get("account", {})

        sd = cls(
            auth=auth,
            parent=parent,  # Will be set by caller if needed
            id=obj.get("id") or kwargs.get("stream_id"),
            transport_description=transport.get("description"),
            transport_version=transport.get("version"),
            update_method=obj.get("updateMethod"),
            data_provider_name=data_provider.get("name"),
            data_provider_key=data_provider.get("key"),
            raw=obj,
            **{k: v for k, v in kwargs.items() if k != "stream_id"},
        )

        if account:
            sd.account_id = account.get("id")
            sd.account_display_name = account.get("displayName")
            sd.account_userid = account.get("userId")

        sd._typed_config = sd._build_typed_config_from_raw()
        sd._extract_sql_metadata()

        return sd

    def generate_config_rpt(self):
        if not self.typed_config:
            return {}

        return self.typed_config.to_dict(return_snake_case=True, for_api=False)

    async def refresh(
        self,
        is_get_account: bool = True,
        is_suppress_no_account_config: bool = True,
        *,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        # Only refresh if stream has an ID (some datasets don't have streams)
        if not self.id:
            return self

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        if is_get_account:
            await self.get_account(
                force_refresh=True,
                context=context,
                is_suppress_no_account_config=is_suppress_no_account_config,
            )

        # the account was handled above; the reload must not read it again
        await super().refresh(
            context=context,
            is_get_account=False,
            is_suppress_no_account_config=is_suppress_no_account_config,
        )

        return self

    async def get(self, **kwargs):
        return await self.refresh(**kwargs)

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        stream_id: str,
        return_raw: bool = False,
        debug_num_stacks_to_drop=2,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        is_get_account: bool = True,
        is_suppress_no_account_config: bool = True,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Get a stream by its ID.

        Args:
            auth: Authentication object
            stream_id: Unique stream identifier
            return_raw: Return raw response without processing
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            debug_api: Enable API debugging
            session: HTTP client session
            is_get_account: If True and account_id is present, retrieve full Account object
            is_suppress_no_account_config: If True, suppress errors when account config is not found
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            DomoStream instance or ResponseGetData if return_raw=True

        Raises:
            Stream_GET_Error: If stream retrieval fails
        """

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = await stream_routes.get_stream_by_id(
            auth=auth,
            stream_id=stream_id,
            context=context,
        )

        if return_raw:
            return res

        stream = cls.from_dict(auth=auth, obj=res.response)

        # Retrieve Account if account_id is present
        if is_get_account and stream.account_id:
            await stream.get_account(
                context=context,
                force_refresh=True,
                is_suppress_no_account_config=is_suppress_no_account_config,
            )
        return stream

    @classmethod
    async def get_entity_by_id(cls, entity_id: str, auth: DomoAuth, **kwargs):
        return await cls.get_by_id(stream_id=entity_id, auth=auth, **kwargs)

    @classmethod
    async def create(
        cls,
        cnfg_body,
        auth: DomoAuth = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await stream_routes.create_stream(
            auth=auth, body=cnfg_body, context=context
        )

    async def update(
        self,
        cnfg_body,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await stream_routes.update_stream(
            auth=self.auth,
            stream_id=self.id,
            body=cnfg_body,
            context=context,
        )
        return res  # noqa: RET504

    def generate_update_body(
        self,
        *,
        data_provider_key: str | None = None,
        transport_description: str | None = None,
        configuration: list[dict] | None = None,
        account_id: int | None = None,
        dataset_name: str | None = None,
        dataset_description: str | None = None,
        update_method: str | None = None,
    ) -> dict:
        """Generate the API body for PUT /api/data/v1/streams/{id}.

        Composes a valid stream update payload from the current stream state,
        with optional overrides for any field. This is the single source of truth
        for how to build stream update bodies.

        Args:
            data_provider_key: Override the dataProvider.key (connector type).
                Defaults to current stream's data_provider_key.
            transport_description: Override the transport.description
                (e.g. 'com.domo.connector.domostats'). Defaults to current.
            configuration: Override the stream configuration list.
                Defaults to current stream's configuration from raw API response.
            account_id: Optional account ID for connectors that require auth.
            dataset_name: Override the dataSource.name. Defaults to parent
                dataset's name.
            dataset_description: Override the dataSource.description.
                Defaults to parent dataset's description.
            update_method: Override the updateMethod (e.g. 'REPLACE', 'APPEND').
                Defaults to current stream's update_method.

        Returns:
            dict: Valid body for PUT /api/data/v1/streams/{id}

        Example:
            >>> stream = await DomoStream.get_by_id(auth, stream_id="123")
            >>> body = stream.generate_update_body(
            ...     data_provider_key="domostats",
            ...     transport_description="com.domo.connector.domostats",
            ...     configuration=[{"name": "report", "value": "cards", "type": "string"}],
            ... )
            >>> await stream.update(body)
        """
        # Resolve overrides with current state as fallback
        dp_key = data_provider_key or self.data_provider_key
        transport_desc = transport_description or self.transport_description
        method = update_method or self.update_method

        # Configuration: use override, or extract from raw API response
        # Internal config keys that cause 500 errors on create/update
        _skip_config_keys = {
            "retry.retryNumber",
            "updatemode.mode",
            "_description_",
        }

        if configuration is not None:
            config = [
                c
                for c in configuration
                if c.get("name") and c.get("name") not in _skip_config_keys
            ]
        else:
            raw_config = self.raw.get("configuration", []) if self.raw else []
            # Strip streamId and internal keys from config items
            config = [
                {
                    "name": c.get("name"),
                    "value": c.get("value"),
                    "type": c.get("type", "string"),
                    **({"category": c["category"]} if "category" in c else {}),
                }
                for c in raw_config
                if c.get("name") and c.get("name") not in _skip_config_keys
            ]

        # Dataset name/description from parent or override
        parent = self.parent
        ds_name = (
            dataset_name or (getattr(parent, "name", None) if parent else None) or ""
        )
        ds_desc = (
            dataset_description
            or (getattr(parent, "description", None) if parent else None)
            or ""
        )

        body: dict[str, Any] = {
            "transport": {
                "type": "CONNECTOR",
                "description": transport_desc,
                "version": str(self.transport_version or "0"),
            },
            "configuration": config,
            "updateMethod": method,
            "dataProvider": {"key": dp_key},
            "dataSource": {
                "name": ds_name,
                "description": ds_desc,
            },
        }

        if account_id is not None:
            body["account"] = {"id": account_id}

        return body

    async def swap_connector(
        self,
        data_provider_key: str,
        transport_description: str,
        configuration: list[dict] | None = None,
        *,
        account_id: int | None = None,
        dataset_name: str | None = None,
        dataset_description: str | None = None,
        update_method: str | None = None,
        is_refresh: bool = True,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoStream:
        """Swap this stream's connector type.

        Changes the dataProvider.key and associated configuration, effectively
        changing how data gets INTO the dataset. The dataset keeps the same
        dataset_id and stream_id — only the connector changes.

        This is the core mechanism for:
        - Changing a dataset's connector type after creation
        - Restoring a deleted connector's dataset with a different connector
        - Migrating data sources between connector types

        Args:
            data_provider_key: The new dataProvider.key (connector type identifier).
                e.g. 'domostats', 'snowflake', 'domo-governance-...'
            transport_description: The new transport description
                (connector class path). e.g. 'com.domo.connector.domostats'
            configuration: The new stream configuration list.
                e.g. [{"name": "report", "value": "cards", "type": "string"}]
            account_id: Optional account ID for connectors that require auth.
                Some connectors (e.g. governance, Snowflake) need an account
                with credentials. Without this, execution will fail with
                AccountAssociationException.
            dataset_name: Override the dataset name. Defaults to current name.
            dataset_description: Override the dataset description.
            update_method: Override the updateMethod. Defaults to current.
            is_refresh: If True, refresh the stream object from the API
                response after the swap. Default True.
            context: Optional RouteContext for API call configuration.
            **context_kwargs: Additional context parameters.

        Returns:
            DomoStream: self, updated with the new connector state.

        Raises:
            Stream_CRUD_Error: If the swap fails.

        Example:
            >>> stream = await DomoStream.get_by_id(auth, stream_id="123")
            >>> # Swap from governance to domostats
            >>> await stream.swap_connector(
            ...     data_provider_key="domostats",
            ...     transport_description="com.domo.connector.domostats",
            ...     configuration=[
            ...         {"name": "report", "value": "cards", "type": "string"},
            ...     ],
            ... )
            >>> # Run the stream with the new connector
            >>> await stream_routes.execute_stream(auth=auth, stream_id=stream.id)

        Note:
            The dataset's `dataProviderType` metadata may still show the
            original connector type after the swap. The stream's
            `dataProvider.key` is what matters for execution.
        """
        body = self.generate_update_body(
            data_provider_key=data_provider_key,
            transport_description=transport_description,
            configuration=configuration,
            account_id=account_id,
            dataset_name=dataset_name,
            dataset_description=dataset_description,
            update_method=update_method,
        )

        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await self.update(body, context=context)

        if is_refresh and res.is_success:
            # Refresh self from the response
            updated = DomoStream.from_dict(
                auth=self.auth,
                obj=res.response,
                parent=self.parent,
            )
            # Copy updated fields back to self
            self.data_provider_key = updated.data_provider_key
            self.data_provider_name = updated.data_provider_name
            self.transport_description = updated.transport_description
            self.transport_version = updated.transport_version
            self.update_method = updated.update_method
            self.account_id = updated.account_id
            self.raw = updated.raw
            self._typed_config = None  # Reset typed config for new provider

        return self

    async def get_account(
        self,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        force_refresh: bool = False,
        is_suppress_no_account_config: bool = True,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> Any | None:  # DomoAccount
        """Retrieve the Account associated with this stream.

        Args:
            session: HTTP client session
            debug_api: Enable API debugging
            force_refresh: If True, refresh even if Account is already set
            is_suppress_no_account_config: If True, suppress errors when account config is not found
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            DomoAccount instance or None if no account_id

        Example:
            >>> stream = await DomoStream.get_by_id(auth=auth, stream_id="123")
            >>> account = await stream.get_account()
            >>> print(f"Account: {account.name}")
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        if not self.account_id:
            return None

        if self.Account is not None and not force_refresh:
            return self.Account

        try:
            self.Account = await DomoAccount.get_by_id(
                auth=self.auth,
                account_id=self.account_id,
                context=context,
                is_use_default_account_class=False,
                is_suppress_no_config=is_suppress_no_account_config,
            )
        except dmde.DomoError as e:
            if is_suppress_no_account_config:
                await logger.warning(
                    f"Warning: Could not retrieve account {self.account_id}: {e}"
                )
                self.Account = None
            else:
                raise

        return self.Account


@dataclass
class DomoStreams(DomoManager):
    streams: list[DomoStream] = field(default=None)

    async def get(
        self,
        search_dataset_name: str | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await dataset_routes_core.search_datasets(
            auth=self.auth,
            search_text=search_dataset_name,
            context=context,
        )

        self.streams = await dmce.gather_with_concurrency(
            *[
                DomoStream.get_by_id(
                    self.auth, stream_id=obj["streamId"], context=context
                )
                for obj in res.response
            ],
            n=10,
        )

        return self.streams

    async def upsert(
        self,
        cnfg_body,
        match_name=None,
        auth: DomoAuth = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await datacenter_routes_core.search_datacenter(
            auth=auth or self.auth,
            entity_type=datacenter_routes_core.Datacenter_Enum.DATASET,
            search_text=match_name,
            context=context,
        )
        datasets = res.response

        existing_ds = next((ds for ds in datasets if ds.name == match_name), None)

        if existing_ds:
            await logger.info(
                f"Updating stream for dataset '{match_name}' (stream_id: {existing_ds.stream_id}) "
                f"because dataset already exists"
            )

            domo_stream = await DomoStream.get_by_id(
                auth=auth, stream_id=existing_ds.stream_id, context=context
            )

            return await domo_stream.update(
                cnfg_body,
                context=context,
            )

        await logger.info(
            f"Creating stream for dataset '{match_name}' because no existing dataset found"
        )

        return await DomoStream.create(cnfg_body, auth=auth, context=context)
