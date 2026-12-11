"""DomoDatasets Manager Class for collection operations on datasets."""

import asyncio
from dataclasses import dataclass, field

import httpx

from ...auth.base import DomoAuth
from ...base.entities import DomoManager
from ...client.context import RouteContext
from ...routes.dataset import core as dataset_routes_core
from .core import DomoDataset


@dataclass
class DomoDatasets(DomoManager):
    """Manager class for searching and retrieving multiple datasets.

    Provides methods for listing and searching datasets in a Domo instance.
    """

    auth: DomoAuth = field(repr=False)
    datasets: list[DomoDataset] = field(default_factory=list)

    @classmethod
    def _to_domo_dataset(cls, dataset_ls: list, auth: DomoAuth) -> list[DomoDataset]:
        """Convert API response list to DomoDataset objects."""
        return [DomoDataset.from_dict(auth=auth, obj=obj) for obj in dataset_ls]

    async def get(
        self,
        search_text: str | None = None,
        maximum: int | None = None,
        data_provider_type: str | None = None,
        hydrate_schedule_state: bool = False,
        hydrate_concurrency: int = 10,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoDataset]:
        """Retrieve datasets from Domo, optionally filtering by search text.

        Args:
            search_text: Optional text to search for in dataset names
            maximum: Maximum number of datasets to return
            data_provider_type: Optional dataset provider type to filter on
            hydrate_schedule_state: If True, hydrate each dataset by ID and stream metadata
                so schedule-dependent properties (`is_manual`, `is_scheduled`) are reliable.
            hydrate_concurrency: Max concurrent dataset hydrations when
                hydrate_schedule_state=True
            debug_api: Enable API debugging
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            session: HTTP client session (optional, will create one with 30s timeout if not provided)
            return_raw: Return raw API response
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            List of DomoDataset objects matching the criteria
        """
        # Create session with longer timeout if not provided
        # Datacenter search API can be slow for large result sets
        close_session = False
        if session is None:
            timeout = httpx.Timeout(30.0, connect=10.0)
            session = httpx.AsyncClient(timeout=timeout, verify=False)
            close_session = True

        try:
            context = RouteContext.build_context(
                context=context,
                session=session,
                debug_api=debug_api,
                debug_num_stacks_to_drop=debug_num_stacks_to_drop,
                **context_kwargs,
            )

            res = await dataset_routes_core.search_datasets(
                auth=self.auth,
                search_text=search_text,
                maximum=maximum,
                data_provider_type=data_provider_type,
                context=context,
            )

            if return_raw:
                return res

            self.datasets = self._to_domo_dataset(
                dataset_ls=res.response or [], auth=self.auth
            )

            if hydrate_schedule_state and self.datasets:
                semaphore = asyncio.Semaphore(max(1, hydrate_concurrency))

                async def _hydrate(dataset: DomoDataset):
                    async with semaphore:
                        await dataset.hydrate_schedule_state(context=context)

                await asyncio.gather(*(_hydrate(ds) for ds in self.datasets))

            return self.datasets
        finally:
            if close_session:
                await session.aclose()

    async def get_by_ids(
        self,
        dataset_ids: list[str],
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoDataset]:
        """Fetch many datasets at once (POST /data/v3/datasources/bulk).

        Each result is dispatched to the right class (DomoDataset /
        DomoDatasetView / DomoSemanticModel) by the factory.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)
        res = await dataset_routes_core.get_datasets_by_ids(
            auth=self.auth, dataset_ids=dataset_ids, context=context
        )
        if return_raw:
            return res
        self.datasets = self._to_domo_dataset(
            dataset_ls=res.response or [], auth=self.auth
        )
        return self.datasets

    async def search(
        self,
        search_text: str,
        maximum: int | None = None,
        data_provider_type: str | None = None,
        hydrate_schedule_state: bool = False,
        hydrate_concurrency: int = 10,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoDataset]:
        """Search for datasets by name.

        Args:
            search_text: Text to search for in dataset names (wildcards supported)
            maximum: Maximum number of datasets to return
            data_provider_type: Optional dataset provider type to filter on
            hydrate_schedule_state: If True, hydrate each dataset by ID and stream metadata
                so schedule-dependent properties (`is_manual`, `is_scheduled`) are reliable.
            hydrate_concurrency: Max concurrent dataset hydrations when
                hydrate_schedule_state=True
            debug_api: Enable API debugging
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            session: HTTP client session (optional, will create one with 30s timeout if not provided)
            return_raw: Return raw API response
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            List of DomoDataset objects matching the search criteria
        """
        return await self.get(
            search_text=search_text,
            maximum=maximum,
            data_provider_type=data_provider_type,
            hydrate_schedule_state=hydrate_schedule_state,
            hydrate_concurrency=hydrate_concurrency,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            session=session,
            return_raw=return_raw,
            context=context,
            **context_kwargs,
        )

    async def search_by_tags(
        self,
        tags: list[str] | str,
        maximum: int | None = None,
        search_text: str | None = None,
        hydrate_schedule_state: bool = False,
        hydrate_concurrency: int = 10,
        debug_api: bool = False,
        debug_num_stacks_to_drop: int = 2,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoDataset]:
        """Search for datasets by tag(s).

        Uses the datacenter search API to find datasets matching the given tag
        filter(s). A single tag string or a list of tag strings may be passed.

        Args:
            tags: Tag filter(s) — a single tag string or a list of tag strings
            maximum: Maximum number of datasets to return
            search_text: Optional text to search for in dataset names (wildcards supported)
            hydrate_schedule_state: If True, hydrate each dataset by ID and stream metadata
                so schedule-dependent properties (`is_manual`, `is_scheduled`) are reliable.
            hydrate_concurrency: Max concurrent dataset hydrations when
                hydrate_schedule_state=True
            debug_api: Enable API debugging
            debug_num_stacks_to_drop: Stack frames to drop for debugging
            session: HTTP client session (optional, will create one with 30s timeout if not provided)
            return_raw: Return raw API response
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            List of DomoDataset objects matching the tag criteria
        """
        # Create session with longer timeout if not provided
        # Datacenter search API can be slow for large result sets
        close_session = False
        if session is None:
            timeout = httpx.Timeout(30.0, connect=10.0)
            session = httpx.AsyncClient(timeout=timeout, verify=False)
            close_session = True

        try:
            context = RouteContext.build_context(
                context=context,
                session=session,
                debug_api=debug_api,
                debug_num_stacks_to_drop=debug_num_stacks_to_drop,
                **context_kwargs,
            )

            res = await dataset_routes_core.search_datasets(
                auth=self.auth,
                search_text=search_text,
                maximum=maximum,
                tags=tags,
                context=context,
            )

            if return_raw:
                return res

            self.datasets = self._to_domo_dataset(
                dataset_ls=res.response or [], auth=self.auth
            )

            if hydrate_schedule_state and self.datasets:
                semaphore = asyncio.Semaphore(max(1, hydrate_concurrency))

                async def _hydrate(dataset: DomoDataset):
                    async with semaphore:
                        await dataset.hydrate_schedule_state(context=context)

                await asyncio.gather(*(_hydrate(ds) for ds in self.datasets))

            return self.datasets
        finally:
            if close_session:
                await session.aclose()
