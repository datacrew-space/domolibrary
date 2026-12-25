"""Proof for the dataset query endpoint while a dataset indexes (issue #1780).

Creates its OWN throwaway dataset on sandbox-instance and deletes it in a `finally`.
`query_dataset_private` cites this test for the claim that the query endpoint 404s
until indexing finishes, and that those 404s log below ERROR.

Run: `uv run pytest tests/integration/api_semantics/dataset_query_indexing_semantics_tests.py --run-integration -m integration -v`
"""

from __future__ import annotations

import asyncio
import uuid

import pandas as pd
import pytest
from crew_logger import CrewLogger
from crew_logger.client.enums import LogLevel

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
ROWS = 3
POLLS = 40


async def test_indexing_404s_raise_not_found_and_log_below_error(
    sandbox_auth, monkeypatch
):
    records: list[tuple[LogLevel, str]] = []

    async def record(self, level, message, **context):
        records.append((level, message))
        return True

    created = await dataset_routes_core.create(
        auth=sandbox_auth,
        dataset_name=f"POC_quiet404_{uuid.uuid4().hex[:8]}",
        schema=SCHEMA,
    )
    dataset_id = created.response["dataSource"]["dataSourceId"]
    ds = await DomoDataset.get_by_id(auth=sandbox_auth, dataset_id=dataset_id)
    try:
        await ds.Data.upload_data(
            upload_df=pd.DataFrame({"id": [1, 2, 3], "label": ["a", "b", "c"]}),
            upload_method="REPLACE",
        )
        monkeypatch.setattr(CrewLogger, "log", record)

        not_found = 0
        count = None
        for _ in range(POLLS):
            try:
                df = await ds.Data.query(
                    sql="SELECT COUNT(*) AS n FROM table", maximum=1
                )
            except DatasetNotFoundError:
                not_found += 1
            else:
                count = int(df["n"].iloc[0])
                if count == ROWS:
                    break
            await asyncio.sleep(5)

        errors = [m for lvl, m in records if lvl >= LogLevel.ERROR]
        assert count == ROWS, f"count never reached {ROWS}; last={count}"
        assert errors == [], f"{not_found} expected 404(s) produced ERROR records"
        assert not_found >= 1, "the query endpoint never 404ed while indexing"
    finally:
        monkeypatch.undo()
        await ds.delete()
