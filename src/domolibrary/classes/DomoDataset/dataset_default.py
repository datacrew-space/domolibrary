"""a class based approach for interacting with Domo Datasets"""

__all__ = [
    "DomoDataset_Default",
]


import asyncio
import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, ClassVar, Literal, overload

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoEntity_w_Lineage
from ...base.exceptions import ClassError
from ...client.context import RouteContext
from ...client.response import ResponseGetData
from ...client.trace_scope import within_trace
from ...routes.dataset import core as dataset_routes_core
from ...routes.dataset import sharing as dataset_routes_sharing
from ...routes.dataset.sharing import ShareDataset_AccessLevelEnum
from ...routes.dataset.stream import Stream_CRUD_Error, create_stream, execute_stream
from ...utils import convert as dmcv
from ...utils.logging.colored_logger import get_colored_logger
from ..DomoGroup.core import DomoGroup
from ..subentity import certification as dmdc
from ..subentity import tags as dmtg
from ..subentity.lineage.publish_models import Origin, is_delivered_type
from ..subentity.schedule import DomoSchedule_Base
from . import ai_readiness as dmdai
from . import lineage
from . import pdp as dmpdp
from . import schema as dmdsc
from . import stream as dmdst
from .access_controller import DomoDatasetAccessController
from .dataset_data import DomoDataset_Data
from .manager_formulas import DomoDataset_FormulasManager

# Imported only to register its classes, so no name is kept here.
del lineage

logger = get_colored_logger()


class DomoDataset_NoTransportType_Error(ClassError):
    """Raised when unable to determine the transport type of a dataset."""

    def __init__(self, cls_instance=None, message: str | None = None, **kwargs):
        if not message:
            message = "Unable to determine the transport type of the dataset."

        super().__init__(cls_instance=cls_instance, message=message, **kwargs)


@dataclass
class DomoDataset_Default(DomoEntity_w_Lineage):
    "interacts with domo datasets"

    entity_type: ClassVar[str] = "DATA_SOURCE"

    id: str
    auth: DomoAuth = field(repr=False)

    display_type: str = ""
    data_provider_type: str = ""
    name: str = ""
    description: str = ""
    row_count: int | None = None
    column_count: int | None = None

    stream_id: int | None = None
    cloud_id: str | None = None

    last_touched_dt: dt.datetime | None = None
    last_updated_dt: dt.datetime | None = None
    created_dt: dt.datetime | None = None

    owner: dict = field(default_factory=dict)
    formulas: dict = field(default_factory=dict)

    Data: DomoDataset_Data | None = field(default=None, repr=False)
    Schema: dmdsc.DomoDataset_Schema | None = field(default=None, repr=False)
    Stream: dmdst.DomoStream | None = field(default=None, repr=False)
    Tags: dmtg.DomoTags | None = field(default=None, repr=False)
    PDP: dmpdp.DatasetPdpPolicies | None = field(default=None, repr=False)

    Access: DomoDatasetAccessController | None = field(default=None, repr=False)

    Formulas: DomoDataset_FormulasManager | None = field(default=None, repr=False)

    Certification: dmdc.DomoCertification | None = field(default=None, repr=False)
    AI_Readiness: dmdai.DomoDataset_AI_Readiness | None = field(
        default=None, repr=False
    )
    _is_schedule_hydrated: bool = field(default=False, repr=False)

    # Include selected computed properties in generic to_dict serialization
    __serialize_properties__: ClassVar[tuple] = ("display_url", "transport_type")

    @property
    def Account(self):
        if self.Stream and self.Stream.Account:
            return self.Stream.Account
        return None

    @property
    def transport_type(self) -> str | None:
        """Get the transport type of the dataset if available.

        Returns None if transport type cannot be determined rather than raising an exception.
        This allows the property to be safely included in serialization.
        """
        transport_key = self.raw.get("transportType") if self.raw else None
        if transport_key:
            return transport_key.upper()

        if self.Stream and self.Stream.transport_description:
            return self.Stream.transport_description.upper()

        # Return None instead of raising to allow safe serialization
        return None

    @staticmethod
    def _transport_origin(obj: dict[str, Any]) -> Origin | None:
        """The origin ``transportType`` decides, or None if the payload has none."""
        transport = (obj.get("transportType") or "").upper()
        if not transport:
            return None
        return {"PUBLISH": Origin.PUBLISHED, "FEDERATED": Origin.FEDERATED}.get(
            transport, Origin.LOCAL
        )

    @property
    def origin(self) -> Origin:
        """Decided by ``transportType``.

        Observed, unverified elsewhere: ``PUBLISH`` on a subscriber's copy of a
        published dataset, ``FEDERATED`` on a federated one. A payload without a
        transport type is ``UNKNOWN`` until a match proves it ``PUBLISHED``.
        """
        return self._transport_origin(self.raw or {}) or super().origin

    @property
    def has_publish_evidence(self) -> bool:
        return is_delivered_type(self.raw or {})

    @staticmethod
    def _is_view(obj: dict[str, Any]) -> bool:
        """Check if a dataset JSON represents a view (dataset-view).

        Args:
            obj: Dataset metadata dictionary

        Returns:
            True if the dataset is a view, False otherwise
        """
        display_type = obj.get("displayType", "").lower()
        data_type = obj.get("dataType", "").lower()
        provider_type = obj.get("providerType", "").lower()

        return any(
            "dataset-view" in dt for dt in [display_type, data_type, provider_type]
        )

    @property
    def is_view(self) -> bool:
        """Check if this dataset is a view."""
        return self._is_view(self.raw) if self.raw else False

    @property
    def Schedule(self) -> "DomoSchedule_Base | None":
        return self.Stream.Schedule if self.Stream and self.Stream.Schedule else None

    @property
    def is_schedule_hydrated(self) -> bool:
        """Whether schedule state has been explicitly hydrated from stream metadata."""
        return self._is_schedule_hydrated

    @property
    def is_manual(self) -> bool:
        """True when composed schedule resolves to manual execution.

        This property is strict by design: callers must either hydrate schedule state
        first or use async helpers that auto-hydrate.
        """
        self._ensure_schedule_resolved_for_property("is_manual")
        if self.Schedule is None:
            # Hydrated + no schedule means there is no stream schedule (manual by default).
            return True
        return self.Schedule.is_manual

    @property
    def is_scheduled(self) -> bool:
        """True when composed schedule resolves to scheduled execution."""
        return not self.is_manual

    def _ensure_schedule_resolved_for_property(self, property_name: str) -> None:
        if self.Schedule is not None or self._is_schedule_hydrated:
            return

        # In sync contexts we can hydrate on-demand.
        try:
            asyncio.get_running_loop()
            in_async_context = True
        except RuntimeError:
            in_async_context = False

        if not in_async_context:
            asyncio.run(self.hydrate_schedule_state())
            return

        raise ClassError(
            cls_instance=self,
            message=(
                f"Unable to resolve '{property_name}' before schedule hydration in async context. "
                "Call 'await dataset.hydrate_schedule_state()' first or use "
                "'await dataset.get_is_manual()' / 'await dataset.get_is_scheduled()'."
            ),
        )

    async def get_is_manual(self) -> bool:
        """Get manual/scheduled state with guaranteed schedule hydration."""
        await self.hydrate_schedule_state()
        return self.is_manual

    async def get_is_scheduled(self) -> bool:
        """Get scheduled state with guaranteed schedule hydration."""
        await self.hydrate_schedule_state()
        return self.is_scheduled

    async def hydrate_schedule_state(
        self,
        force_refresh: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> "DomoDataset_Default":
        """Hydrate schedule state for this dataset.

        Search-index dataset payloads omit `streamId` and schedule fields, so this
        method rehydrates dataset metadata by ID and fetches stream metadata when
        available.
        """
        if self._is_schedule_hydrated and not force_refresh:
            return self

        context = RouteContext.build_context(context=context, **context_kwargs)

        # Ensure we have full dataset metadata (search index payloads can be sparse).
        if force_refresh or self.stream_id is None:
            refreshed = await self.get_by_id(
                auth=self.auth,
                dataset_id=self.id,
                is_get_account=False,
                context=context,
            )

            self.raw = refreshed.raw
            self.stream_id = refreshed.stream_id
            self.data_provider_type = refreshed.data_provider_type
            self.display_type = refreshed.display_type
            self.name = refreshed.name
            self.description = refreshed.description
            self.row_count = refreshed.row_count
            self.column_count = refreshed.column_count
            self.owner = refreshed.owner
            self.formulas = refreshed.formulas

        if self.stream_id is not None:
            self.Stream = await dmdst.DomoStream.get_by_id(
                auth=self.auth,
                stream_id=str(self.stream_id),
                is_get_account=False,
                context=context,
            )
        else:
            self.Stream = None

        self._is_schedule_hydrated = True
        return self

    def __post_init__(self):
        super().__post_init__()
        self.enable_federation_support()

        # Lineage implemented by parent post init
        self.Data = DomoDataset_Data.from_parent(parent=self)
        self.Schema = dmdsc.DomoDataset_Schema.from_parent(parent=self)
        self.Tags = dmtg.DomoTags.from_parent(parent=self)
        self.Access = DomoDatasetAccessController.from_parent(parent=self)

        # Only instantiate Stream if dataset has a stream_id
        if self.stream_id:
            self.Stream = self.Stream or dmdst.DomoStream.from_parent(
                parent=self, stream_id=str(self.stream_id)
            )

        # Local stream composition exists, but schedule state isn't guaranteed
        # until stream metadata is fetched by stream ID.
        self._is_schedule_hydrated = False

        self.PDP = dmpdp.DatasetPdpPolicies.from_parent(parent=self)
        self.Formulas = DomoDataset_FormulasManager.from_parent(parent=self)

        self.Certification = dmdc.DomoCertification.from_parent(parent=self)

        self.AI_Readiness = dmdai.DomoDataset_AI_Readiness.from_parent(parent=self)

    @property
    def display_url(self) -> str:
        return f"https://{self.auth.domo_instance}.domo.com/datasources/{self.id}/details/overview"

    def to_dict(
        self, override_fn: Callable | None = None, return_snake_case: bool = False
    ) -> dict:
        """Serialize dataset and composed objects for export/debugging."""
        if override_fn:
            return override_fn(self)

        result = super().to_dict(return_snake_case=return_snake_case)

        if self.Stream:
            stream_key = "stream" if return_snake_case else "Stream"
            result[stream_key] = self.Stream.to_dict(
                return_snake_case=return_snake_case
            )

        return result

    @classmethod
    def from_dict(
        cls,
        auth: DomoAuth,
        obj: dict[str, Any],
        is_use_default_dataset_class: bool = True,
        new_cls=None,
        **kwargs,
    ) -> "DomoDataset_Default":
        if not is_use_default_dataset_class:
            if not new_cls:
                raise NotImplementedError(
                    "Must provide new_cls if not using default dataset class"
                )
            cls = new_cls

        formulas = obj.get("properties", {}).get("formulas", {}).get("formulas", {})

        dataset_id = obj.get("id") or obj.get("databaseId")
        if not dataset_id:
            raise ValueError("Dataset response must have either 'id' or 'databaseId'")

        # get_by_id passes these as routing hints; they are not dataclass fields.
        kwargs.pop("check_is_published", None)
        kwargs.pop("parent_auth_retrieval_fn", None)
        kwargs.pop("parent_auth", None)

        ds = cls(
            auth=auth,
            id=dataset_id,
            raw=obj,
            display_type=obj.get("displayType", ""),
            data_provider_type=obj.get("dataProviderType", ""),
            name=obj.get("name", ""),
            description=obj.get("description", ""),
            owner=obj.get("owner", {}),
            stream_id=obj.get("streamId"),
            cloud_id=obj.get("cloudId"),
            last_touched_dt=dmcv.convert_epoch_millisecond_to_datetime(
                obj.get("lastTouched")
            ),
            last_updated_dt=dmcv.convert_epoch_millisecond_to_datetime(
                obj.get("lastUpdated")
            ),
            created_dt=dmcv.convert_epoch_millisecond_to_datetime(obj.get("created")),
            row_count=int(obj.get("rowCount") or 0),
            column_count=int(obj.get("columnCount") or 0),
            formulas=formulas,
            **kwargs,
        )

        return ds  # noqa: RET504

    async def duplicate(
        self,
        new_name: str | None = None,
        *,
        new_description: str | None = None,
        override_data_provider_key: str | None = None,
        override_transport_description: str | None = None,
        override_configuration: list[dict] | None = None,
        override_account_id: int | None = None,
        is_execute: bool = False,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> "DomoDataset_Default":
        """Duplicate this dataset by creating a new stream+dataset with the same connector config.

        Creates a new dataset with the same connector type and configuration as
        this dataset. Optionally overrides the connector at creation time (useful
        for creating a dataset with a different connector from the start).

        Args:
            new_name: Name for the new dataset. Defaults to
                "{current_name} (Copy)".
            new_description: Description for the new dataset. Defaults to
                current description.
            override_data_provider_key: Override the connector type for the
                new dataset. Defaults to current stream's dataProvider.key.
            override_transport_description: Override the transport description.
                Defaults to current stream's transport.description.
            override_configuration: Override the stream configuration.
                Defaults to current stream's configuration.
            override_account_id: Account ID for connectors requiring auth.
            is_execute: If True, run the stream immediately after creation.
            context: Optional RouteContext for API call configuration.
            **context_kwargs: Additional context parameters.

        Returns:
            DomoDataset_Default: The newly created dataset (hydrated).

        Raises:
            ValueError: If this dataset has no stream (cannot duplicate
                non-connector datasets this way).
            Stream_CRUD_Error: If stream creation fails.

        Example:
            >>> ds = await DomoDataset.get_by_id(auth, dataset_id="abc123")
            >>> # Simple duplicate with same connector
            >>> new_ds = await ds.duplicate()
            >>>
            >>> # Duplicate with a different connector
            >>> new_ds = await ds.duplicate(
            ...     new_name="My Dataset (DomoStats)",
            ...     override_data_provider_key="domostats",
            ...     override_transport_description="com.domo.connector.domostats",
            ...     override_configuration=[
            ...         {"name": "report", "value": "cards", "type": "string"},
            ...     ],
            ...     is_execute=True,
            ... )

        Note:
            Some built-in connectors (like domostats) may reuse existing
            streams when creating via POST /api/data/v1/streams. If you need
            a guaranteed new stream, use a connector that creates fresh streams
            (e.g. governance, third-party connectors).
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        # Hydrate stream if needed
        if not self.Stream or not self.Stream.id:
            await self.hydrate_schedule_state(force_refresh=True, context=context)

        if not self.Stream or not self.Stream.id:
            raise ValueError(
                f"Cannot duplicate dataset '{self.name}' ({self.id}): "
                "no stream found. Only connector-backed datasets can be duplicated."
            )

        # Resolve overrides
        dp_key = override_data_provider_key or self.Stream.data_provider_key
        transport_desc = (
            override_transport_description or self.Stream.transport_description
        )
        config = override_configuration
        if config is None:
            raw_config = (
                self.Stream.raw.get("configuration", []) if self.Stream.raw else []
            )
            # Internal config keys that cause 500 errors on create
            _skip_config_keys = {
                "retry.retryNumber",
                "updatemode.mode",
                "_description_",
            }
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

        ds_name = new_name or f"{self.name} (Copy)"
        ds_desc = new_description or self.description or ""

        # Build the create body
        # Note: API expects version "0" on create, not the source's version
        body: dict[str, Any] = {
            "transport": {
                "type": "CONNECTOR",
                "description": transport_desc,
                "version": "0",
            },
            "configuration": config,
            "updateMethod": self.Stream.update_method or "REPLACE",
            "dataProvider": {"key": dp_key},
            "dataSource": {
                "name": ds_name,
                "description": ds_desc,
            },
        }

        if override_account_id is not None:
            body["account"] = {"id": override_account_id}

        # Create the new stream+dataset
        res = await create_stream(auth=self.auth, body=body, context=context)

        if not res.is_success:
            raise Stream_CRUD_Error(
                operation="create",
                message=f"Failed to duplicate dataset '{self.name}'",
                res=res,
            )

        # Extract the new dataset ID from the response
        new_dataset_id = res.response.get("dataSource", {}).get("id")
        if not new_dataset_id:
            raise Stream_CRUD_Error(
                operation="create",
                message="Stream creation succeeded but no dataset ID in response",
                res=res,
            )

        # Get the new dataset (hydrated)
        new_ds = await self.get_by_id(
            auth=self.auth,
            dataset_id=new_dataset_id,
            is_get_account=False,
            context=context,
        )

        # Optionally execute the stream
        if is_execute and new_ds.stream_id:
            await execute_stream(
                auth=self.auth,
                stream_id=str(new_ds.stream_id),
                context=context,
            )

        return new_ds

    @overload
    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        dataset_id: str,
        debug_api: bool = False,
        return_raw: Literal[True] = True,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 2,
        is_use_default_dataset_class: bool = False,
        parent_class: str | None = None,
        is_get_account: bool = True,
        is_suppress_no_account_config: bool = True,
        check_if_published: bool | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        max_subscriptions_to_check: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ResponseGetData: ...

    @overload
    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        dataset_id: str,
        debug_api: bool = False,
        return_raw: Literal[False] = False,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 2,
        is_use_default_dataset_class: bool = False,
        parent_class: str | None = None,
        is_get_account: bool = True,
        is_suppress_no_account_config: bool = True,
        check_if_published: bool | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        max_subscriptions_to_check: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> "DomoDataset_Default": ...

    @classmethod
    @within_trace
    async def get_by_id(
        cls,
        auth: DomoAuth,
        dataset_id: str,
        debug_api: bool = False,
        return_raw: bool = False,
        session: httpx.AsyncClient | None = None,
        debug_num_stacks_to_drop: int = 2,
        is_use_default_dataset_class: bool = False,
        parent_class: str | None = None,
        is_get_account: bool = True,
        is_suppress_no_account_config: bool = True,
        check_if_published: bool | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        max_subscriptions_to_check: int | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """retrieves dataset metadata

        Args:
            auth: Authentication object for API requests
            dataset_id: Dataset identifier to fetch
            debug_api: Enable verbose API logging
            return_raw: If True return the raw response object
            check_if_published: When True attempt to resolve publish subscriptions.
                If None and either parent_auth or parent_auth_retrieval_fn is provided, defaults to True.
            parent_auth_retrieval_fn: Callable used to obtain publisher auth for publish checks
            parent_auth: Pre-existing publisher auth (alternative to parent_auth_retrieval_fn)
            max_subscriptions_to_check: Optional limit passed to the PublishResolver
        """
        # Auto-enable publish checking when parent auth is provided (either directly or via retrieval fn)
        # unless explicitly disabled
        if (parent_auth_retrieval_fn or parent_auth) and check_if_published is None:
            check_if_published = True

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )
        # Override parent_class if explicitly provided
        if parent_class:
            context.parent_class = parent_class

        res = await dataset_routes_core.get_dataset_by_id(
            auth=auth,
            dataset_id=dataset_id,
            context=context,
        )

        if return_raw:
            return res

        obj = res.response

        # Validate response is a dict
        if not isinstance(obj, dict):
            raise ValueError(
                f"Expected dict response from API, got {type(obj).__name__}: {obj}"
            )

        # Check if published (for federated datasets)
        # Only attempt probe if we have a way to get parent auth
        is_published = False
        subscription = None
        if (
            check_if_published
            and cls._transport_origin(obj) in (None, Origin.PUBLISHED)
            and (parent_auth_retrieval_fn or parent_auth)
        ):
            # TODO: Future enhancement - use lineage-based class selection
            # Instead of checking here, we could:
            # 1. Create dataset with from_dict
            # 2. Call: lineage = await DomoLineage.get_lineage_from_entity(
            #       entity=ds, check_is_published=True, parent_auth_retrieval_fn=...)
            # 3. Use FederationContext on the returned DomoDataset for published/federated behavior
            # For now, keep existing probe pattern
            await logger.info(
                f"Lineage publish probe: testing for published state on {dataset_id} "
                f"with parent_auth={'set' if parent_auth else 'unset'}, "
                f"parent_auth_retrieval_fn={'set' if parent_auth_retrieval_fn else 'unset'}"
            )
            await logger.debug(
                f"Checking if dataset {dataset_id} is published",
                extra={
                    "dataset_id": dataset_id,
                    "check_if_published": check_if_published,
                },
            )
            probe = await cls.probe_is_published(
                entity_name=obj.get("name"),
                entity_id=dataset_id,
                subscriber_auth=auth,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                session=session,
                debug_api=debug_api,
                max_subscriptions_to_check=max_subscriptions_to_check,
                context=context,
            )
            is_published = probe.is_published
            subscription = probe.subscription

            await logger.debug(
                f"Probe results: is_published={is_published}, has_subscription={subscription is not None}",
                extra={
                    "dataset_id": dataset_id,
                    "is_published": is_published,
                    "has_subscription": subscription is not None,
                    "subscription_id": subscription.id if subscription else None,
                },
            )

        ds = cls.from_dict(
            obj=obj,
            auth=auth,
            new_cls=cls,
            is_use_default_dataset_class=is_use_default_dataset_class,
            check_is_published=is_published,  # Used for class selection only
            parent_auth_retrieval_fn=parent_auth_retrieval_fn,
            parent_auth=parent_auth,
        )

        if is_published and subscription:
            await logger.debug(
                f"Hydrating publish helper for dataset {dataset_id}",
                extra={
                    "dataset_id": dataset_id,
                    "subscription_id": subscription.id,
                },
            )
            helper = ds.enable_federation_support()
            helper.hydrate_from_existing(
                subscription=subscription,
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                content_type="DATA_SOURCE",
                entity_id=str(dataset_id),
            )
            # Update Lineage.Federation so publish info is accessible via ds.Lineage.Federation
            if ds.Lineage:
                ds.Lineage.Federation = helper
                await logger.info(
                    f"✅ Lineage.Federation assigned for dataset {dataset_id}",
                    extra={
                        "dataset_id": dataset_id,
                        "subscription_id": subscription.id,
                    },
                )
            else:
                await logger.warning(
                    f"⚠️ Lineage is None, cannot assign Federation for dataset {dataset_id}",
                    extra={"dataset_id": dataset_id},
                )
        elif check_if_published:
            await logger.debug(
                f"Skipping publish helper hydration: is_published={is_published}, has_subscription={subscription is not None}",
                extra={
                    "dataset_id": dataset_id,
                    "is_published": is_published,
                    "has_subscription": subscription is not None,
                },
            )

        if ds.Stream:
            await ds.Stream.refresh(
                is_get_account=is_get_account,
                is_suppress_no_account_config=is_suppress_no_account_config,
                context=context,
            )

        # Auto-trace lineage if parent_auth_retrieval_fn is provided
        if parent_auth_retrieval_fn and ds.Lineage:
            await ds.Lineage.get(
                parent_auth_retrieval_fn=parent_auth_retrieval_fn,
                parent_auth=parent_auth,
                session=session,
                debug_api=debug_api,
                context=context,
            )

        return ds

    @classmethod
    async def get_entity_by_id(cls, auth: DomoAuth, entity_id: str, **kwargs):
        return await cls.get_by_id(dataset_id=entity_id, auth=auth, **kwargs)

    async def delete(
        self,
        dataset_id: str | None = None,
        auth: DomoAuth | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        dataset_id = dataset_id or self.id
        auth = auth or self.auth

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await dataset_routes_core.delete(
            auth=auth, dataset_id=dataset_id, context=context
        )

        return res  # noqa: RET504

    async def update_properties(
        self,
        name: str | None = None,
        description: str | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Update this datasource's name and/or description.

        Applies to datasets, dataset views, and data models alike. Updates the
        local ``name``/``description`` on success.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)
        res = await dataset_routes_core.update_dataset_properties(
            auth=self.auth,
            dataset_id=self.id,
            name=name,
            description=description,
            context=context,
        )
        if name is not None:
            self.name = name
        if description is not None:
            self.description = description
        return res

    async def share(
        self,
        member,  # DomoUser or DomoGroup
        auth: DomoAuth | None = None,
        share_type: ShareDataset_AccessLevelEnum = ShareDataset_AccessLevelEnum.CAN_SHARE,
        is_send_email=False,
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

        body = dataset_routes_sharing.generate_share_dataset_payload(
            entity_type="GROUP" if isinstance(member, DomoGroup) else "USER",
            entity_id=member.id if isinstance(member.id, str) else str(member.id),
            access_level=share_type,
            is_send_email=is_send_email,
        )

        res = await dataset_routes_sharing.share_dataset(
            auth=auth or self.auth,
            dataset_id=self.id,
            body=body,
            context=context,
        )

        return res  # noqa: RET504

    @classmethod
    async def create(
        cls,
        auth: DomoAuth,
        dataset_name: str,
        dataset_type: str = "api",
        schema: dict | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> "DomoDataset_Default":
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        schema = schema or {
            "columns": [
                {"name": "col1", "type": "LONG", "upsertKey": False},
                {"name": "col2", "type": "STRING", "upsertKey": False},
            ]
        }

        res = await dataset_routes_core.create(
            dataset_name=dataset_name,
            dataset_type=dataset_type,
            schema=schema,
            auth=auth,
            context=context,
        )

        if return_raw:
            return res

        dataset_id = res.response.get("dataSource").get("dataSourceId")

        return await cls.get_by_id(
            dataset_id=dataset_id,
            auth=auth,
            context=context,
        )
