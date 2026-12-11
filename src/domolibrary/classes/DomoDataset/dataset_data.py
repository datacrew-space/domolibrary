"""a class based approach for interacting with Domo Datasets"""

__all__ = [
    "DomoDataset_Data",
]


import asyncio
import io
from dataclasses import dataclass

import httpx
import pandas as pd

from ...base.entities import DomoSubEntity
from ...base.exceptions import DomoError
from ...client.context import RouteContext
from ...client.response import ResponseGetData
from ...routes.dataset import core as dataset_routes_core
from ...routes.dataset import exceptions as dataset_routes_exceptions
from ...routes.dataset import query as dataset_routes_query
from ...routes.dataset import upload as dataset_routes_upload
from ...routes.dataset.exceptions import (
    DatasetNotFoundError as RouteDatasetNotFoundError,
)
from ...routes.dataset.exceptions import QueryRequestError as RouteQueryRequestError
from ...utils import chunk_execution as dmce
from ...utils.logging.colored_logger import get_colored_logger

logger = get_colored_logger()


@dataclass
class DomoDataset_Data(DomoSubEntity):
    "interacts with domo datasets"

    async def query(
        self,
        sql: str,
        session: httpx.AsyncClient | None = None,
        filter_pdp_policy_id_ls: list[int] | None = None,  # filter by pdp policy
        loop_until_end: bool = False,  # retrieve all available rows
        limit=100,  # maximum rows to return per request.  refers to PAGINATION
        skip=0,
        maximum=100,  # equivalent to the LIMIT or TOP clause in SQL, the number of rows to return total
        return_raw: bool = False,
        debug_api: bool = False,
        debug_loop: bool = False,
        debug_num_stacks_to_drop: int = 2,
        timeout_seconds=10,  # larger API requests may require a longer response time
        maximum_retry: int = 5,
        is_return_dataframe: bool = True,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> pd.DataFrame:
        auth = self.parent.auth
        dataset_id = self.parent.id

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            debug_num_stacks_to_drop=debug_num_stacks_to_drop,
            **context_kwargs,
        )

        res = None
        retry = 1

        if filter_pdp_policy_id_ls and not isinstance(filter_pdp_policy_id_ls, list):
            filter_pdp_policy_id_ls = [int(filter_pdp_policy_id_ls)]

        while (not res or not res.is_success) and retry <= maximum_retry:
            try:
                res = await dataset_routes_query.query_dataset_private(
                    auth=auth,
                    dataset_id=dataset_id,
                    sql=sql,
                    maximum=maximum,
                    filter_pdp_policy_id_ls=filter_pdp_policy_id_ls,
                    skip=skip,
                    limit=limit,
                    loop_until_end=loop_until_end,
                    return_raw=return_raw,
                    debug_loop=debug_loop,
                    timeout_seconds=timeout_seconds,
                    context=context,
                )

                if return_raw:
                    return res

            except (RouteDatasetNotFoundError, RouteQueryRequestError):
                raise

            except DomoError as e:
                if retry <= maximum_retry and e:
                    await logger.warning(
                        f"⚠️ Error.  Attempt {retry} / {maximum_retry} - {e} - while query dataset {self.id} in {self.auth.domo_instance} with {sql}"
                    )

                if retry == maximum_retry:
                    raise

                retry += 1

        if not is_return_dataframe:
            return res.response

        return pd.DataFrame(res.response)

    async def index(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ResponseGetData:
        """Ask Domo to index this dataset's pending data versions.

        Indexing is asynchronous: this returns before the queryable row count reflects
        recent uploads or deletes (and SQL queries 404 until the first index finishes);
        both rest on observed runs, not verified. Poll `SELECT COUNT(*)` until it equals
        the expected value. The response carries a `requestKey`, not an index id; see
        `routes.dataset.index_dataset`.

        Args:
            debug_api: log the underlying request.
            session: optional shared httpx client.
            context: optional RouteContext (extra kwargs are merged into it).

        Returns:
            ResponseGetData from `index_dataset`.

        Raises:
            Dataset_CRUD_Error: Domo rejected the request.

        Example: `await ds.Data.index()`
        """
        auth = self.parent.auth
        dataset_id = self.parent.id

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        return await dataset_routes_upload.index_dataset(
            auth=auth, dataset_id=dataset_id, context=context
        )

    async def upload_data(
        self,
        upload_df: pd.DataFrame = None,
        upload_df_ls: list[pd.DataFrame] | None = None,
        upload_file: io.TextIOWrapper | None = None,
        upload_method: str = "REPLACE",  # APPEND or REPLACE
        partition_key: str | None = None,
        is_index: bool = True,
        dataset_upload_id: str | None = None,
        session: httpx.AsyncClient = None,
        debug_api: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ResponseGetData:
        """Upload rows to this dataset: open session, upload parts, commit, optionally index.

        Args:
            upload_df: one DataFrame to upload (columns in schema order, no header sent).
            upload_df_ls: several DataFrames, uploaded as parts of ONE session (overrides
                `upload_df`).
            upload_file: open CSV text file, uploaded instead of DataFrames when given.
            upload_method: "REPLACE" (default; new data replaces the untagged dataset
                contents) or "APPEND". Ignored when `partition_key` is set: the commit is
                then forced to APPEND with `dataTag=partition_key`.
            partition_key: data tag (partition) to store the rows under, e.g. "2025-01";
                None uploads untagged data. A tagged upload is ADDITIVE next to untagged
                data: the untagged rows keep counting in the dataset total, see
                tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_tagged_upload_is_additive_and_untagged_version_is_listed.
            is_index: index after committing (default True). Indexing is asynchronous, so
                row counts are stale until it finishes; poll the count.
            dataset_upload_id: reuse an existing upload session id instead of opening one.
            session: optional shared httpx client.
            debug_api: log the underlying requests.
            context: optional RouteContext.

        Returns:
            ResponseGetData of the index call when `is_index` else of the commit.

        Raises:
            UploadDataError: a stage failed (stage 1 is retried up to 5 times first).

        Related: tagged data is listed by `list_partitions`; untagged data only by
        `list_data_versions`; `delete_data_version` removes a version by id.

        Example: `await ds.Data.upload_data(upload_df=df, partition_key="2025-01")`
        """
        auth = self.parent.auth
        dataset_id = self.parent.id

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        upload_df_ls = upload_df_ls or [upload_df]

        status_message = f"{dataset_id} {partition_key} | {auth.domo_instance}"

        # stage 1 get uploadId
        retry = 1
        while dataset_upload_id is None and retry < 5:
            try:
                await logger.debug(f"Starting Stage 1 - {status_message}")

                res = await dataset_routes_upload.upload_dataset_stage_1(
                    auth=auth,
                    dataset_id=dataset_id,
                    partition_tag=partition_key,
                    context=context,
                )
                await logger.debug(
                    f"Stage 1 response -- {res.status} for {status_message}"
                )

                dataset_upload_id = res.response

            except dataset_routes_exceptions.UploadDataError as e:
                await logger.warning(f"{e} - attempt{retry}")
                retry += 1

                if retry == 5:
                    await logger.error(
                        f"failed to upload data for {dataset_id} in {auth.domo_instance}"
                    )
                    raise e

                await asyncio.sleep(5)

        # stage 2 upload_dataset
        if upload_file:
            await logger.debug(f"Starting Stage 2 - upload file for {status_message}")

            res = await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    dataset_routes_upload.upload_dataset_stage_2_file(
                        auth=auth,
                        dataset_id=dataset_id,
                        upload_id=dataset_upload_id,
                        part_id=1,
                        data_file=upload_file,
                        context=context,
                    )
                ],
            )

        else:
            await logger.debug(
                f"Starting Stage 2 - {len(upload_df_ls)} parts for {status_message}"
            )

            res = await dmce.gather_with_concurrency(
                n=60,
                *[  # noqa: B026
                    dataset_routes_upload.upload_dataset_stage_2_df(
                        auth=auth,
                        dataset_id=dataset_id,
                        upload_id=dataset_upload_id,
                        part_id=index + 1,
                        upload_df=df,
                        context=context,
                    )
                    for index, df in enumerate(upload_df_ls)
                ],
            )

        await logger.debug(f"Stage 2 - upload data: complete for {status_message}")

        # stage 3 commit_data
        await logger.debug(
            f"Starting Stage 3 - commit dataset_upload_id for {status_message}"
        )

        await asyncio.sleep(5)  # wait for uploads to finish

        res = await dataset_routes_upload.upload_dataset_stage_3(
            auth=auth,
            dataset_id=dataset_id,
            upload_id=dataset_upload_id,
            update_method=upload_method,
            partition_tag=partition_key,
            is_index=False,
            context=context,
        )

        await logger.debug(f"Stage 3 - commit dataset: complete for {status_message}")

        if is_index:
            await asyncio.sleep(3)
            return await self.index(context=context)

        return res

    async def list_partitions(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[dict]:
        """List the TAGGED partitions of this dataset.

        Args:
            debug_api: log the underlying requests.
            session: optional shared httpx client.
            context: optional RouteContext.

        Returns:
            list of dicts `{"dataId": int, "partitionId": str, "dateCompleted": str,
            "rowCount": int}`. Untagged data is NOT included even though it counts toward
            the dataset total; use `list_data_versions`, see
            tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_tagged_upload_is_additive_and_untagged_version_is_listed.

        Raises:
            DatasetNotFoundError: Domo answered 404.
            Dataset_GET_Error: any other non-2xx response.

        Example: `parts = await ds.Data.list_partitions()`
        """
        auth = self.parent.auth
        dataset_id = self.parent.id

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await dataset_routes_upload.list_partitions(
            auth=auth, dataset_id=dataset_id, context=context
        )
        return res.response

    async def delete_partition(
        self,
        dataset_partition_id: str,
        empty_df: pd.DataFrame = None,
        is_index: bool = True,
        debug_api: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ResponseGetData | dict:
        """Delete one tagged partition (data tag) from this dataset.

        When `empty_df` is None this first queries one row for the schema and uploads an
        empty frame under the tag, then runs delete stage 1 (mark the version deleted),
        stage 2 (drop the tag association) and indexes. Only real tags work; untagged data
        cannot be deleted by tag ("null" is rejected with 404), use `delete_data_version`,
        see tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_untagged_data_cannot_be_deleted_by_tag.

        Args:
            dataset_partition_id: the data tag, e.g. "2025-01".
            empty_df: pre-built empty DataFrame with the dataset's columns (skips the
                schema query and the empty upload).
            is_index: index after the empty upload.
            debug_api: log the underlying requests.
            return_raw: return the last ResponseGetData instead of its `.response`.
            context: optional RouteContext.

        Returns:
            the `.response` of the final index call (or the ResponseGetData if `return_raw`).

        Raises:
            Dataset_CRUD_Error: a delete stage was rejected.

        Indexing is asynchronous, so counts are stale until it finishes.

        Example: `await ds.Data.delete_partition("2025-01")`
        """
        auth = self.parent.auth
        dataset_id = self.parent.id

        context = RouteContext.build_context(
            context=context,
            session=None,  # Preserve original behavior
            debug_api=debug_api,
            **context_kwargs,
        )

        if empty_df is None:
            empty_df = await self.query(
                sql="SELECT * from table limit 1",
                context=context,
            )

            await self.upload_data(
                upload_df=empty_df.head(0),
                upload_method="REPLACE",
                is_index=is_index,
                partition_key=dataset_partition_id,
                context=context,
            )

        await logger.debug("Starting Stage 1 - delete partition")

        res = await dataset_routes_core.delete_partition_stage_1(
            auth=auth,
            dataset_id=dataset_id,
            dataset_partition_id=dataset_partition_id,
            context=context,
        )
        await logger.debug(f"Stage 1 response -- {res.status}")

        await logger.debug("Starting Stage 2")

        res = await dataset_routes_core.delete_partition_stage_2(
            auth=auth,
            dataset_id=dataset_id,
            dataset_partition_id=dataset_partition_id,
            context=context,
        )

        await logger.debug(f"Stage 2 response -- {res.status}")

        await logger.debug("Starting Stage 3")

        res = await dataset_routes_upload.index_dataset(
            auth=auth, dataset_id=dataset_id, context=context
        )
        await logger.debug(f"Stage 3 response -- {res.status}")

        if return_raw:
            return res

        return res.response

    async def list_data_versions(
        self,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[dict]:
        """List every data version of this dataset, tagged and untagged.

        Args:
            debug_api: log the underlying request.
            session: optional shared httpx client.
            context: optional RouteContext.

        Returns:
            list of dicts `{"partitionId": str | None, "dataId": int}`. The untagged
            ("null partition") version has `partitionId` None, which `list_partitions`
            omits, see
            tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_tagged_upload_is_additive_and_untagged_version_is_listed.

        Raises:
            Dataset_GET_Error: non-2xx response.

        Example: `untagged = [v for v in await ds.Data.list_data_versions() if v["partitionId"] is None]`
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await dataset_routes_upload.list_data_versions(
            auth=self.parent.auth, dataset_id=self.parent.id, context=context
        )
        return res.response

    async def delete_data_version(
        self,
        data_id: int,
        is_index: bool = True,
        debug_api: bool = False,
        session: httpx.AsyncClient = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ResponseGetData:
        """Delete one data version by id, leaving every other version in place.

        This is how to remove the untagged ("null partition") data while keeping tagged
        partitions, see
        tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_delete_untagged_data_version_keeps_tagged_partitions.

        Args:
            data_id: integer `dataId` from `list_data_versions`.
            is_index: index afterwards (default True). Indexing is asynchronous: poll the
                row count until it drops.
            debug_api: log the underlying requests.
            session: optional shared httpx client.
            context: optional RouteContext.

        Returns:
            ResponseGetData of the index call when `is_index`, else of the delete.

        Raises:
            ValueError: `data_id` is not an int.
            Dataset_CRUD_Error: Domo rejected the delete or index.

        Example: `await ds.Data.delete_data_version(1)`
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await dataset_routes_upload.delete_data_version(
            auth=self.parent.auth,
            dataset_id=self.parent.id,
            data_id=data_id,
            context=context,
        )

        if is_index:
            return await self.index(context=context)

        return res

    async def truncate(
        self,
        is_index: bool = True,
        empty_df: pd.DataFrame = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        execute_reset = await asyncio.to_thread(
            input, "This function will delete all rows.  Type BLOW_ME_AWAY to execute:"
        )

        if execute_reset != "BLOW_ME_AWAY":
            await logger.info("You didn't type BLOW_ME_AWAY, moving on.")
            return None

        context = RouteContext.build_context(context=context, **context_kwargs)

        # create empty dataset to retain schema
        if not isinstance(empty_df, pd.DataFrame):
            empty_df = await self.query(
                sql="SELECT * from table limit 1",
                context=context,
            )

        empty_df = pd.DataFrame(columns=empty_df.columns)

        res = await self.upload_data(
            upload_df=empty_df,
            upload_method="REPLACE",
            is_index=is_index,
            context=context,
        )

        # get partition list
        partition_list = await self.list_partitions(context=context)
        if len(partition_list) == 0:
            return res

        partition_list = dmce.chunk_list(partition_list, 100)

        for index, pl in enumerate(partition_list):
            await logger.info(f"🥫 starting chunk {index + 1} of {len(partition_list)}")

            await asyncio.gather(
                *[
                    self.delete_partition(
                        dataset_partition_id=partition.get("partitionId"),
                        empty_df=empty_df,
                        context=context,
                    )
                    for partition in pl
                ]
            )
            if is_index:
                await self.index(context=context)

        return res
