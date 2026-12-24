"""Proofs for Domo dataset data versions (`dataId`), tagged and untagged.

Each test creates its OWN throwaway dataset on sandbox-instance and deletes it in a
`finally`; nothing else is touched. Docstrings in `routes/dataset/upload.py`,
`routes/dataset/core.py` and `classes/DomoDataset/dataset_data.py` cite these tests.

Run: `uv run pytest tests/integration/api_semantics/dataset_data_version_semantics_tests.py --run-integration -m integration -v`
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid

import pandas as pd
import pytest

from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.routes import dataset as dataset_routes
from domolibrary.routes.dataset import core as dataset_routes_core
from domolibrary.routes.dataset import upload as dataset_routes_upload
from domolibrary.routes.dataset.exceptions import (
    Dataset_CRUD_Error,
    DatasetNotFoundError,
)

SCHEMA = {
    "columns": [
        {"type": "LONG", "name": "id"},
        {"type": "STRING", "name": "month"},
    ]
}
UNTAGGED_ROWS = 3
TAGGED_ROWS = 2


@contextlib.asynccontextmanager
async def _throwaway_dataset(auth):
    """Create `POC_dataversion_<rand>`; always hard-delete it afterwards.

    The delete goes through the route by id, so it runs even when the lookup that
    builds the entity fails after the create.
    """
    created = await dataset_routes_core.create(
        auth=auth,
        dataset_name=f"POC_dataversion_{uuid.uuid4().hex[:8]}",
        schema=SCHEMA,
    )
    dataset_id = created.response["dataSource"]["dataSourceId"]
    try:
        yield await DomoDataset.get_by_id(auth=auth, dataset_id=dataset_id)
    finally:
        await dataset_routes_core.delete(auth=auth, dataset_id=dataset_id)


async def _wait_for_count(ds, expected: int, attempts: int = 40) -> int | None:
    """Poll COUNT(*) until it equals `expected` (query 404s until indexed)."""
    n = None
    for _ in range(attempts):
        try:
            df = await ds.Data.query(sql="SELECT COUNT(*) AS n FROM table", maximum=1)
            n = int(df["n"].iloc[0])
            if n == expected:
                return n
        except DatasetNotFoundError:
            pass
        await asyncio.sleep(5)
    return n


async def _load_untagged_plus_one_tagged(ds) -> None:
    await ds.Data.upload_data(
        upload_df=pd.DataFrame({"id": [1, 2, 3], "month": ["x"] * UNTAGGED_ROWS}),
        upload_method="REPLACE",
    )
    assert await _wait_for_count(ds, UNTAGGED_ROWS) == UNTAGGED_ROWS
    await ds.Data.upload_data(
        upload_df=pd.DataFrame({"id": [10, 11], "month": ["2025-01"] * TAGGED_ROWS}),
        upload_method="APPEND",
        partition_key="2025-01",
    )
    total = UNTAGGED_ROWS + TAGGED_ROWS
    assert await _wait_for_count(ds, total) == total


async def test_tagged_upload_is_additive_and_untagged_version_is_listed(sandbox_auth):
    async with _throwaway_dataset(sandbox_auth) as ds:
        await _load_untagged_plus_one_tagged(ds)

        # additive: the untagged rows still count next to the tagged ones (asserted by
        # the helper: total == 5), and list_partitions shows only the tagged one
        partitions = await ds.Data.list_partitions()
        assert [p["partitionId"] for p in partitions] == ["2025-01"]
        assert partitions[0]["rowCount"] == TAGGED_ROWS

        versions = await ds.Data.list_data_versions()
        untagged = [v for v in versions if v["partitionId"] is None]
        tagged = [v for v in versions if v["partitionId"] == "2025-01"]
        assert len(untagged) == 1
        assert len(tagged) == 1
        assert untagged[0]["dataId"] != tagged[0]["dataId"]
        assert tagged[0]["dataId"] == partitions[0]["dataId"]


async def test_delete_untagged_data_version_keeps_tagged_partitions(sandbox_auth):
    async with _throwaway_dataset(sandbox_auth) as ds:
        await _load_untagged_plus_one_tagged(ds)

        versions = await ds.Data.list_data_versions()
        untagged_id = next(v["dataId"] for v in versions if v["partitionId"] is None)

        await ds.Data.delete_data_version(untagged_id)

        # only the untagged rows leave the queryable total
        assert await _wait_for_count(ds, TAGGED_ROWS) == TAGGED_ROWS
        after = await ds.Data.list_data_versions()
        assert [v["partitionId"] for v in after] == ["2025-01"]
        partitions = await ds.Data.list_partitions()
        assert [(p["partitionId"], p["rowCount"]) for p in partitions] == [
            ("2025-01", TAGGED_ROWS)
        ]


async def test_delete_nonexistent_data_id_is_noop_and_missing_dataset_raises(
    sandbox_auth,
):
    async with _throwaway_dataset(sandbox_auth) as ds:
        # a dataset with no data yet lists no versions
        assert await ds.Data.list_data_versions() == []

        await _load_untagged_plus_one_tagged(ds)
        before = await ds.Data.list_data_versions()

        res = await dataset_routes_upload.delete_data_version(
            auth=sandbox_auth, dataset_id=ds.id, data_id=999_999
        )
        assert res.status == 200
        assert await ds.Data.list_data_versions() == before

    with pytest.raises(ValueError):
        await dataset_routes_upload.delete_data_version(
            auth=sandbox_auth, dataset_id=ds.id, data_id="1"
        )

    missing = "00000000-0000-0000-0000-000000000000"
    with pytest.raises(Dataset_CRUD_Error) as exc:
        await dataset_routes_upload.delete_data_version(
            auth=sandbox_auth, dataset_id=missing, data_id=1
        )
    assert exc.value.res.status == 400
    # listing an unknown dataset is an empty list, not an error
    res = await dataset_routes_upload.list_data_versions(
        auth=sandbox_auth, dataset_id=missing
    )
    assert res.response == []


async def test_index_dataset_returns_a_request_key_not_an_index_id(sandbox_auth):
    async with _throwaway_dataset(sandbox_auth) as ds:
        await ds.Data.upload_data(
            upload_df=pd.DataFrame({"id": [1, 2, 3], "month": ["x"] * UNTAGGED_ROWS}),
            upload_method="REPLACE",
            is_index=False,
        )
        res = await dataset_routes_upload.index_dataset(
            auth=sandbox_auth, dataset_id=ds.id
        )
        assert isinstance(res.response, dict)
        assert "requestKey" in res.response
        assert "indexId" not in res.response
        assert await _wait_for_count(ds, UNTAGGED_ROWS) == UNTAGGED_ROWS


@pytest.mark.parametrize("tag", ["null", "NULL", "None"])
async def test_untagged_data_cannot_be_deleted_by_tag(sandbox_auth, tag):
    async with _throwaway_dataset(sandbox_auth) as ds:
        await ds.Data.upload_data(
            upload_df=pd.DataFrame({"id": [1, 2, 3], "month": ["x"] * UNTAGGED_ROWS}),
            upload_method="REPLACE",
        )
        assert await _wait_for_count(ds, UNTAGGED_ROWS) == UNTAGGED_ROWS

        with pytest.raises(Dataset_CRUD_Error) as exc:
            await dataset_routes_core.delete_partition_stage_1(
                auth=sandbox_auth, dataset_id=ds.id, dataset_partition_id=tag
            )
        assert exc.value.res.status == 404
        assert await _wait_for_count(ds, UNTAGGED_ROWS) == UNTAGGED_ROWS
