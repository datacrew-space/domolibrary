"""Dataset upload and data operations."""

from __future__ import annotations

import io

import pandas as pd

from ...auth.base import DomoAuth
from ...client import (
    get_data as gd,
)
from ...client import (
    response as rgd,
)
from ...client.context import RouteContext
from ...utils.logging.colored_logger import LogDecoratorConfig, log_call
from ...utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .exceptions import (
    Dataset_CRUD_Error,
    Dataset_GET_Error,
    DatasetNotFoundError,
    UploadDataError,
)


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def upload_dataset_stage_1(
    auth: DomoAuth,
    dataset_id: str,
    partition_tag: str | None = None,  # synonymous with data_tag
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    return_raw: bool = False,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Open an upload session (stage 1 of 3) and return its `upload_id`.

    Domo terms: POST /api/data/v3/datasources/{id}/uploads. Nothing is visible in the
    dataset until stage 3 commits the session.

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of an existing dataset.
        partition_tag: optional data tag (a partition key such as "2025-01"). When set the
            session is opened with `dataTag` and `appendId="latest"`; leave None for an
            untagged (unpartitioned) upload.
        return_raw: return the raw response instead of unwrapping the upload id.

    Returns:
        ResponseGetData whose `.response` is the upload id string (the raw dict with
        `return_raw=True`).

    Raises:
        UploadDataError: non-2xx response, or no `uploadId` in the body.

    Related: stage 2 is `upload_dataset_stage_2_df`/`_file`, stage 3 is
    `upload_dataset_stage_3`; `DomoDataset_Data.upload_data` runs all three.
    Tagged uploads add a data version next to untagged data, see
    tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_tagged_upload_is_additive_and_untagged_version_is_listed.

    Example: `upload_id = (await upload_dataset_stage_1(auth=auth, dataset_id=ds_id)).response`
    """

    url = f"https://{auth.domo_instance}.domo.com/api/data/v3/datasources/{dataset_id}/uploads"

    # base body assumes no paritioning
    body = {"action": None, "appendId": None}

    params = None

    if partition_tag:
        params = {"dataTag": partition_tag}
        body.update({"appendId": "latest"})  # type: ignore

    res = await gd.get_data(
        auth=auth,
        url=url,
        method="POST",
        body=body,
        params=params,
        context=context,
    )

    if not res.is_success:
        raise UploadDataError(stage_num=1, dataset_id=dataset_id, res=res)

    if return_raw:
        return res

    upload_id = res.response.get("uploadId")

    if not upload_id:
        raise UploadDataError(
            stage_num=1,
            dataset_id=dataset_id,
            res=res,
            message="no upload_id",
        )

    res.response = upload_id

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def upload_dataset_stage_2_file(
    auth: DomoAuth,
    dataset_id: str,
    upload_id: str,  # must originate from  a stage_1 upload response
    data_file: io.TextIOWrapper | None = None,
    # only necessary if streaming multiple files into the same partition (multi-part upload)
    part_id: int = 2,
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Upload a CSV file object as one part of an open upload session (stage 2 of 3).

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of the dataset the session belongs to.
        upload_id: id returned by `upload_dataset_stage_1`.
        data_file: open text file of header-less CSV rows matching the dataset schema.
        part_id: 1-based part number; use distinct ids to stream several parts into one session.

    Returns:
        ResponseGetData with `upload_id`, `dataset_id` and `part_id` attributes added.

    Raises:
        UploadDataError: non-2xx response (stage 2).

    The data is not live until `upload_dataset_stage_3` commits the session.

    Example: `await upload_dataset_stage_2_file(auth=auth, dataset_id=ds_id, upload_id=up_id, data_file=fh, part_id=1)`
    """

    url = f"https://{auth.domo_instance}.domo.com/api/data/v3/datasources/{dataset_id}/uploads/{upload_id}/parts/{part_id}"

    body = data_file

    res = await gd.get_data(
        url=url,
        method="PUT",
        auth=auth,
        content_type="text/csv",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise UploadDataError(stage_num=2, dataset_id=dataset_id, res=res)

    res.upload_id = upload_id
    res.dataset_id = dataset_id
    res.part_id = part_id

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def upload_dataset_stage_2_df(
    auth: DomoAuth,
    dataset_id: str,
    upload_id: str,  # must originate from  a stage_1 upload response
    upload_df: pd.DataFrame,
    part_id: int = 2,  # only necessary if streaming multiple files into the same partition (multi-part upload)
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Upload a DataFrame as one part of an open upload session (stage 2 of 3).

    The frame is serialised as header-less CSV, so its columns must be in the dataset
    schema's order.

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of the dataset the session belongs to.
        upload_id: id returned by `upload_dataset_stage_1`.
        upload_df: rows to send.
        part_id: 1-based part number; use distinct ids to stream several parts into one session.

    Returns:
        ResponseGetData with `upload_id`, `dataset_id` and `part_id` attributes added.

    Raises:
        UploadDataError: non-2xx response (stage 2).

    The data is not live until `upload_dataset_stage_3` commits the session.

    Example: `await upload_dataset_stage_2_df(auth=auth, dataset_id=ds_id, upload_id=up_id, upload_df=df, part_id=1)`
    """

    url = f"https://{auth.domo_instance}.domo.com/api/data/v3/datasources/{dataset_id}/uploads/{upload_id}/parts/{part_id}"

    body = upload_df.to_csv(header=False, index=False)

    # if debug:

    res = await gd.get_data(
        url=url,
        method="PUT",
        auth=auth,
        content_type="text/csv",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise UploadDataError(stage_num=2, dataset_id=dataset_id, res=res)

    res.upload_id = upload_id
    res.dataset_id = dataset_id
    res.part_id = part_id

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def upload_dataset_stage_3(
    auth: DomoAuth,
    dataset_id: str,
    upload_id: str,  # must originate from  a stage_1 upload response
    update_method: str = "REPLACE",  # accepts REPLACE or APPEND
    partition_tag: str | None = None,  # synonymous with data_tag
    is_index: bool = False,  # index after uploading
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Commit an upload session (stage 3 of 3), creating a new data version.

    Domo terms: PUT .../uploads/{upload_id}/commit. A REPLACE or tagged commit creates a
    data version (a `dataId`); see `list_data_versions`.

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of the dataset the session belongs to.
        upload_id: id returned by `upload_dataset_stage_1`.
        update_method: "REPLACE" (new data replaces the untagged dataset contents) or
            "APPEND". Ignored when `partition_tag` is set: the commit body is then forced
            to action "APPEND" with `dataTag=partition_tag` and `appendId="latest"`.
        partition_tag: data tag (partition key) to store the rows under; None for untagged.
        is_index: ask Domo to index in the same call. Indexing is asynchronous; row counts
            are stale until it finishes (poll the count rather than sleeping).

    Returns:
        ResponseGetData with `upload_id` and `dataset_id` attributes added.

    Raises:
        UploadDataError: non-2xx response (stage 3).

    A tagged commit does NOT replace or remove untagged data; both stay in the total, see
    tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_tagged_upload_is_additive_and_untagged_version_is_listed.

    Example: `await upload_dataset_stage_3(auth=auth, dataset_id=ds_id, upload_id=up_id, partition_tag="2025-01")`
    """
    context = RouteContext.build_context(context=context, **context_kwargs)

    url = f"https://{auth.domo_instance}.domo.com/api/data/v3/datasources/{dataset_id}/uploads/{upload_id}/commit"

    body = {"index": is_index, "action": update_method}

    if partition_tag:
        body.update(
            {
                "action": "APPEND",
                "dataTag": partition_tag,
                "appendId": "latest" if partition_tag else None,
                "index": is_index,
            }
        )

    res = await gd.get_data(
        auth=auth,
        method="PUT",
        url=url,
        body=body,
        context=context,
    )

    if not res.is_success:
        raise UploadDataError(stage_num=3, dataset_id=dataset_id, res=res)

    res.upload_id = upload_id
    res.dataset_id = dataset_id

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def index_dataset(
    auth: DomoAuth,
    dataset_id: str,
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Ask Domo to index all pending data versions of a dataset.

    Domo terms: POST .../indexes with `dataIds: []`. Indexing is asynchronous: the call
    returns before the queryable row count reflects new uploads or deleted versions, and
    SQL queries 404 until the first index completes (both rest on observed runs, not
    verified). Poll `SELECT COUNT(*)` until it equals the expected value; do not sleep
    blindly.

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of an existing dataset.

    Returns:
        ResponseGetData; `.response` is a dict with a `requestKey` and no `indexId`, so
        it cannot be passed to `index_status`, see
        tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_index_dataset_returns_a_request_key_not_an_index_id.

    Raises:
        Dataset_CRUD_Error: non-2xx response.

    Example: `await index_dataset(auth=auth, dataset_id=ds_id)`
    """

    url = f"https://{auth.domo_instance}.domo.com/api/data/v3/datasources/{dataset_id}/indexes"

    body = {"dataIds": []}

    res = await gd.get_data(
        auth=auth,
        method="POST",
        body=body,
        url=url,
        context=context,
    )

    if not res.is_success:
        raise Dataset_CRUD_Error(dataset_id=dataset_id, res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def index_status(
    auth: DomoAuth,
    dataset_id: str,
    index_id: str,
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Get the completion status of an index started by `index_dataset`.

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of the dataset that was indexed.
        index_id: an index id. `index_dataset` does not return one (it returns a
            `requestKey`); where Domo exposes index ids is not verified.

    Returns:
        ResponseGetData; `.response` is Domo's status payload for that index.

    Raises:
        Dataset_GET_Error: non-2xx response.

    Example: `await index_status(auth=auth, dataset_id=ds_id, index_id=idx)`
    """

    url = f"https://{auth.domo_instance}.domo.com/api/data/v3/datasources/{dataset_id}/indexes/{index_id}/statuses"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if not res.is_success:
        raise Dataset_GET_Error(dataset_id=dataset_id, res=res)

    return res


def generate_list_partitions_body(limit: int = 100, offset: int = 0) -> dict:
    return {
        "paginationFields": [
            {
                "fieldName": "datecompleted",
                "sortOrder": "DESC",
                "filterValues": {"MIN": None, "MAX": None},
            }
        ],
        "limit": limit,
        "offset": offset,
    }


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def list_partitions(
    auth: DomoAuth,
    dataset_id: str,
    body: dict | None = None,
    debug_loop: bool = False,
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List the TAGGED partitions of a dataset (not the untagged data).

    Domo terms: POST /api/query/v1/datasources/{id}/partition/list, paged with limit/offset
    in the body until exhausted.

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of an existing dataset.
        body: optional request body; defaults to `generate_list_partitions_body()`.
        debug_loop: log each page of the paging loop.

    Returns:
        ResponseGetData whose `.response` is a list of dicts like
        `{"dataId": 2, "partitionId": "2025-01", "dateCompleted": "...", "rowCount": 2}`.

    Raises:
        DatasetNotFoundError: Domo answered 404 "Not Found".
        Dataset_GET_Error: any other non-2xx response.

    Untagged ("null partition") data is NOT listed here even though it counts toward the
    dataset total; use `list_data_versions` to see it, see
    tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_tagged_upload_is_additive_and_untagged_version_is_listed.

    Example: `parts = (await list_partitions(auth=auth, dataset_id=ds_id)).response`
    """

    body = body or generate_list_partitions_body()

    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/datasources/{dataset_id}/partition/list"

    offset_params = {
        "offset": "offset",
        "limit": "limit",
    }

    def arr_fn(res) -> list[dict]:
        return res.response

    res = await gd.looper(
        auth=auth,
        method="POST",
        url=url,
        arr_fn=arr_fn,
        body=body,
        offset_params_in_body=True,
        offset_params=offset_params,
        loop_until_end=True,
        debug_loop=debug_loop,
        context=context,
    )

    if res.status == 404 and res.response == "Not Found":
        raise DatasetNotFoundError(dataset_id=dataset_id, res=res)

    if not res.is_success:
        raise Dataset_GET_Error(dataset_id=dataset_id, res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def list_data_versions(
    auth: DomoAuth,
    dataset_id: str,
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """List every data version (`dataId`) of a dataset, tagged AND untagged.

    Domo terms: GET /api/data/v3/datasources/{id}/partitions. A REPLACE commit and a
    tagged commit each create one data version. Unlike `list_partitions`, this includes the untagged
    ("null partition") version, which has `partitionId` None. A dataset with no data
    yet, and an id Domo does not know, both return an empty list rather than an error,
    see tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_delete_nonexistent_data_id_is_noop_and_missing_dataset_raises.

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of the dataset.

    Returns:
        ResponseGetData whose `.response` is a list of dicts
        `{"partitionId": "2025-01" | None, "dataId": 2}`. Row counts are not included;
        use `list_partitions` for `rowCount` of tagged partitions.

    Raises:
        Dataset_GET_Error: non-2xx response.

    The untagged version is listed distinctly from tagged ones, see
    tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_tagged_upload_is_additive_and_untagged_version_is_listed. After
    `delete_data_version` the deleted id disappears from this list, see
    tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_delete_untagged_data_version_keeps_tagged_partitions.

    Example: `versions = (await list_data_versions(auth=auth, dataset_id=ds_id)).response`
    """

    url = f"https://{auth.domo_instance}.domo.com/api/data/v3/datasources/{dataset_id}/partitions"

    res = await gd.get_data(
        auth=auth,
        method="GET",
        url=url,
        context=context,
    )

    if not res.is_success:
        raise Dataset_GET_Error(dataset_id=dataset_id, res=res)

    return res


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def delete_data_version(
    auth: DomoAuth,
    dataset_id: str,
    data_id: int,
    *,  # Make following params keyword-only
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Delete one data version by its integer `dataId`, tagged or untagged.

    Domo terms: DELETE /api/query/v1/datasources/{id}/{dataId}. This is the only route
    that can remove the untagged ("null partition") data, which `delete_partition_stage_1`
    cannot address by tag. Other versions are untouched. Indexing is asynchronous: call
    `index_dataset` and poll the row count before expecting the total to drop.

    Args:
        auth: Domo auth for the target instance.
        dataset_id: id of the dataset.
        data_id: integer id from `list_data_versions` (`dataId`). Must be an int; a bool or
            non-integer raises ValueError before any request.

    Returns:
        ResponseGetData with an empty `.response` on success (HTTP 200).

    Raises:
        ValueError: `data_id` is not an integer.
        Dataset_CRUD_Error: non-2xx response. An unknown dataset id answers HTTP 400
            (not 404), proven by the no-op test cited below.

    Deleting a `data_id` that does not exist on an existing dataset succeeds (HTTP 200,
    idempotent), see
    tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_delete_nonexistent_data_id_is_noop_and_missing_dataset_raises.
    The effect on totals and partitions is proven by
    tests/integration/api_semantics/dataset_data_version_semantics_tests.py::test_delete_untagged_data_version_keeps_tagged_partitions.

    Example: `await delete_data_version(auth=auth, dataset_id=ds_id, data_id=1)`
    """

    if isinstance(data_id, bool) or not isinstance(data_id, int):
        raise ValueError(f"data_id must be an int, got {data_id!r}")

    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/datasources/{dataset_id}/{data_id}"

    res = await gd.get_data(
        auth=auth,
        method="DELETE",
        url=url,
        context=context,
    )

    if not res.is_success:
        raise Dataset_CRUD_Error(dataset_id=dataset_id, res=res)

    return res
