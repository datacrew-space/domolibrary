"""Proofs for how data parts behave INSIDE one partition tag (basis for rolling partitions).

Questions, each answered by a test on its own throwaway sandbox-instance dataset:

1. Does an APPEND upload under a tag that already exists add a second data part or replace?
2. Does a REPLACE upload under an existing tag replace only that tag?
3. Can one data part of a multi-part tag be deleted while its sibling stays?

Run: `uv run pytest tests/integration/api_semantics/dataset_partition_part_semantics_tests.py --run-integration -m integration -v`
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid

import pandas as pd

from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.routes import dataset as dataset_routes
from domolibrary.routes.dataset import core as dataset_routes_core
from domolibrary.routes.dataset.exceptions import DatasetNotFoundError

SCHEMA = {
    "columns": [
        {"type": "LONG", "name": "id"},
        {"type": "STRING", "name": "label"},
    ]
}


@contextlib.asynccontextmanager
async def _throwaway_dataset(auth):
    """Create `POC_parts_<rand>`; always hard-delete it afterwards."""
    created = await dataset_routes_core.create(
        auth=auth,
        dataset_name=f"POC_parts_{uuid.uuid4().hex[:8]}",
        schema=SCHEMA,
    )
    dataset_id = created.response["dataSource"]["dataSourceId"]
    try:
        yield await DomoDataset.get_by_id(auth=auth, dataset_id=dataset_id)
    finally:
        await dataset_routes_core.delete(auth=auth, dataset_id=dataset_id)


async def _wait_for_count(ds, expected: int, attempts: int = 40) -> int | None:
    """Poll COUNT(*) until it equals `expected` (the query 404s until indexed)."""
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


def _rows(start: int, n: int, label: str) -> pd.DataFrame:
    return pd.DataFrame({"id": range(start, start + n), "label": [label] * n})


async def _versions(ds, tag: str) -> list[int]:
    return sorted(
        v["dataId"]
        for v in await ds.Data.list_data_versions()
        if v["partitionId"] == tag
    )


async def test_append_under_an_existing_tag_adds_a_second_data_part(sandbox_auth):
    async with _throwaway_dataset(sandbox_auth) as ds:
        await ds.Data.upload_data(
            upload_df=_rows(0, 3, "a"), upload_method="APPEND", partition_key="2026"
        )
        assert await _wait_for_count(ds, 3) == 3
        await ds.Data.upload_data(
            upload_df=_rows(10, 2, "b"), upload_method="APPEND", partition_key="2026"
        )
        assert await _wait_for_count(ds, 5) == 5, (
            "second APPEND under the tag replaced or lost rows"
        )

        assert len(await _versions(ds, "2026")) == 2, (
            "expected two data parts under one tag"
        )


async def test_replace_under_an_existing_tag_replaces_only_that_tag(sandbox_auth):
    async with _throwaway_dataset(sandbox_auth) as ds:
        await ds.Data.upload_data(
            upload_df=_rows(0, 3, "a"), upload_method="APPEND", partition_key="2025"
        )
        await ds.Data.upload_data(
            upload_df=_rows(10, 2, "b"), upload_method="APPEND", partition_key="2026"
        )
        assert await _wait_for_count(ds, 5) == 5

        await ds.Data.upload_data(
            upload_df=_rows(20, 4, "c"), upload_method="REPLACE", partition_key="2026"
        )
        assert await _wait_for_count(ds, 7) == 7, (
            "REPLACE under a tag must keep the other tag"
        )
        assert len(await _versions(ds, "2026")) == 1


async def test_one_data_part_of_a_tag_can_be_deleted_while_its_sibling_stays(
    sandbox_auth,
):
    async with _throwaway_dataset(sandbox_auth) as ds:
        await ds.Data.upload_data(
            upload_df=_rows(0, 3, "a"), upload_method="APPEND", partition_key="2026"
        )
        assert await _wait_for_count(ds, 3) == 3
        await ds.Data.upload_data(
            upload_df=_rows(10, 2, "b"), upload_method="APPEND", partition_key="2026"
        )
        assert await _wait_for_count(ds, 5) == 5
        first, second = await _versions(ds, "2026")

        await ds.Data.delete_data_version(first)
        assert await _wait_for_count(ds, 2) == 2, (
            "deleting one part must keep the sibling's rows"
        )
        assert await _versions(ds, "2026") == [second]
