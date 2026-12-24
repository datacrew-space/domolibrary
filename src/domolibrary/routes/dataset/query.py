"""Dataset query operations."""

from __future__ import annotations

import re

from ...auth import developer as dmda_developer
from ...auth.base import DomoAuth
from ...client import (
    get_data as gd,
)
from ...client import (
    response as rgd,
)
from ...client.context import RouteContext
from ...utils.logging.colored_logger import LogDecoratorConfig, log_call
from ...utils.logging.expected_status import expected_statuses
from ...utils.logging.processors import DomoEntityExtractor, DomoEntityResultProcessor
from .exceptions import Dataset_CRUD_Error, DatasetNotFoundError, QueryRequestError


@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def query_dataset_public(
    dev_auth: dmda_developer.DomoDeveloperAuth,
    dataset_id: str,
    sql: str,
    *,
    context: RouteContext | None = None,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """query for hitting public apis, requires client_id and secret authentication"""

    url = f"https://api.domo.com/v1/datasets/query/execute/{dataset_id}?IncludeHeaders=true"

    body = {"sql": sql}

    res = await gd.get_data(
        auth=dev_auth,
        url=url,
        method="POST",
        body=body,
        context=context,
    )

    if not res.is_success:
        raise Dataset_CRUD_Error(dataset_id=dataset_id, res=res)

    return res


@expected_statuses(404)
@gd.route_function
@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def query_dataset_private(
    auth: DomoAuth,
    dataset_id: str,
    sql: str,
    loop_until_end: bool = False,  # retrieve all available rows
    limit: int = 100,  # maximum rows to return per request.  refers to PAGINATION
    skip: int = 0,
    maximum: int = 100,  # equivalent to the LIMIT or TOP clause in SQL, the number of rows to return total
    filter_pdp_policy_id_ls: list[int] | None = None,
    timeout_seconds: int = 10,
    debug_loop: bool = False,
    *,
    context: RouteContext | None = None,
    return_raw: bool = False,
    **context_kwargs,
) -> rgd.ResponseGetData:
    """Run a SQL query against a dataset; the rows are on the response's ``.response``.

    Posts to ``/api/query/v1/execute/{dataset_id}`` and pages with ``limit`` and
    ``offset`` appended to ``sql``. Any LIMIT or OFFSET already in ``sql`` is
    stripped, because ``maximum`` (total rows) and ``limit`` (rows per request)
    control paging. Set ``loop_until_end=True`` to drain every row.

    Domo behavior (proven in
    ``tests/integration/api_semantics/dataset_query_indexing_semantics_tests.py``):

    - Right after rows are committed, the endpoint answers 404 "Not Found" until
      indexing finishes. A caller that waits on indexing should catch
      ``DatasetNotFoundError`` and retry.
    - That 404 is declared with ``expected_statuses(404)``, so it logs at DEBUG
      and does not produce ERROR records. Other failures still log at ERROR.
    - Row counts lag commits: poll ``SELECT COUNT(*) FROM table`` until it equals
      the count you expect.

    Args:
        auth: Authenticated Domo session.
        dataset_id: Dataset to query.
        sql: SQL against the table name ``table``.
        loop_until_end: Page through all rows.
        limit: Rows per request.
        skip: Row offset to start from.
        maximum: Total rows to return.
        filter_pdp_policy_id_ls: PDP policy ids to apply to the query.
        timeout_seconds: Seconds per request.
        debug_loop: Log each page at DEBUG.
        context: Prebuilt ``RouteContext``.
        return_raw: Return the ``ResponseGetData`` without parsing.

    Returns:
        ``ResponseGetData``; the rows (``list[dict]``) are on ``.response``.

    Raises:
        DatasetNotFoundError: 404 "Not Found": the dataset is missing or not yet
            indexed.
        QueryRequestError: any other failed query, or unexpected column format.
    """
    url = f"https://{auth.domo_instance}.domo.com/api/query/v1/execute/{dataset_id}"

    offset_params = {
        "offset": "offset",
        "limit": "limit",
    }

    def body_fn(skip, limit, body: dict[str, object]):
        # Strip any existing LIMIT/OFFSET clauses from the SQL to avoid duplication
        cleaned_sql = re.sub(r"\s+limit\s+\d+", "", sql, flags=re.IGNORECASE)
        cleaned_sql = re.sub(r"\s+offset\s+\d+", "", cleaned_sql, flags=re.IGNORECASE)

        body.update({"sql": f"{cleaned_sql} limit {limit} offset {skip}"})

        if filter_pdp_policy_id_ls:
            body.update(  # type: ignore
                {
                    "context": {
                        "dataControlContext": {
                            "filterGroupIds": filter_pdp_policy_id_ls,
                            "previewPdp": True,
                        }
                    }
                }
            )

        return body

    def arr_fn(res: rgd.ResponseGetData) -> list[dict]:
        rows_ls = res.response.get("rows", [])
        columns_ls: list[str] = res.response.get("columns", [])

        if not isinstance(columns_ls, list) or any(
            not isinstance(c, str) for c in columns_ls
        ):
            raise QueryRequestError(
                dataset_id=dataset_id,
                sql=sql,
                res=res,
                message=f"Unexpected 'columns' format: {columns_ls!r}",
            )

        output: list[dict] = []
        for row in rows_ls or []:
            # defensive: limit mapping to min shared length
            width = min(len(columns_ls), len(row))
            row_dict = {columns_ls[i]: row[i] for i in range(width)}
            # Optionally: if len(row) != len(columns_ls) you can log or raise
            output.append(row_dict)

        return output

    res = await gd.looper(
        auth=auth,
        method="POST",
        url=url,
        body={"sql": sql},
        arr_fn=arr_fn,
        offset_params=offset_params,
        limit=limit,
        skip=skip,
        maximum=maximum,
        body_fn=body_fn,
        return_raw=return_raw,
        loop_until_end=loop_until_end,
        timeout_seconds=timeout_seconds,
        debug_loop=debug_loop,
        context=context,
    )

    if return_raw:
        return res

    if res.status == 404 and res.response == "Not Found":
        raise DatasetNotFoundError(
            dataset_id=dataset_id,
            res=res,
        )

    if res.status == 400 and res.response == "Bad Request":
        raise QueryRequestError(dataset_id=dataset_id, sql=sql, res=res)

    if not res.is_success:
        raise QueryRequestError(dataset_id=dataset_id, sql=sql, res=res)

    return res
