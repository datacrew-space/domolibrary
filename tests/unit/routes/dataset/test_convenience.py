from __future__ import annotations

import pandas as pd
import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.dataset import convenience as conv
from domolibrary.routes.dataset.exceptions import DatasetNotFoundError

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)


def _res(response=None, is_success=True, status=200):
    return ResponseGetData(
        status=status,
        response=response if response is not None else {},
        is_success=is_success,
    )


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "customer_id": ["A", "B"],
            "sales_amount": [1.5, 2.5],
            "units_sold": [1, 2],
            "is_active": [True, False],
            "signup_date": pd.to_datetime(["2025-01-01", "2025-02-01"]),
        }
    )


def test_generate_schema_from_dataframe_detects_types():
    df = _sample_df()

    schema = conv.generate_schema_from_dataframe(df, upsert_key="customer_id")

    columns_by_name = {c["name"]: c for c in schema["columns"]}
    assert columns_by_name["customer_id"]["type"] == "STRING"
    assert columns_by_name["customer_id"]["upsertKey"] is True
    assert columns_by_name["sales_amount"]["type"] == "DOUBLE"
    assert columns_by_name["units_sold"]["type"] == "LONG"
    assert columns_by_name["is_active"]["type"] == "STRING"
    assert columns_by_name["signup_date"]["type"] == "DATETIME"
    assert columns_by_name["sales_amount"]["upsertKey"] is False


def test_generate_schema_from_dataframe_column_types_override():
    df = _sample_df()

    schema = conv.generate_schema_from_dataframe(
        df, column_types={"units_sold": "DOUBLE"}
    )

    columns_by_name = {c["name"]: c for c in schema["columns"]}
    assert columns_by_name["units_sold"]["type"] == "DOUBLE"


@pytest.mark.asyncio
async def test_upload_dataframe_creates_dataset_when_not_found(monkeypatch):
    df = _sample_df()
    captured = {}

    async def fake_search_datasets(**kwargs):
        return _res(response=[])

    async def fake_create(**kwargs):
        captured["create"] = kwargs
        return _res(response={"id": "DS-NEW"})

    async def fake_stage_1(**kwargs):
        return _res(response="upload-1")

    async def fake_stage_2_df(**kwargs):
        captured["stage_2"] = kwargs
        return _res()

    async def fake_stage_3(**kwargs):
        captured["stage_3"] = kwargs
        return _res(response={"ok": True})

    async def fake_index(**kwargs):
        captured["index"] = kwargs
        return _res(response={"indexed": True})

    monkeypatch.setattr(conv, "search_datasets", fake_search_datasets)
    monkeypatch.setattr(conv, "create", fake_create)
    monkeypatch.setattr(conv, "upload_dataset_stage_1", fake_stage_1)
    monkeypatch.setattr(conv, "upload_dataset_stage_2_df", fake_stage_2_df)
    monkeypatch.setattr(conv, "upload_dataset_stage_3", fake_stage_3)
    monkeypatch.setattr(conv, "index_dataset", fake_index)

    res = await conv.upload_dataframe(
        auth=token_auth,
        dataset_name="domolibrary demo dataset",
        df=df,
        upsert_key="customer_id",
    )

    assert res.dataset_id == "DS-NEW"
    assert captured["create"]["dataset_name"] == "domolibrary demo dataset"
    created_columns = {c["name"]: c for c in captured["create"]["schema"]["columns"]}
    assert created_columns["customer_id"]["upsertKey"] is True
    assert captured["stage_2"]["dataset_id"] == "DS-NEW"
    assert captured["stage_3"]["update_method"] == "REPLACE"
    assert captured["index"]["dataset_id"] == "DS-NEW"


@pytest.mark.asyncio
async def test_upload_dataframe_amends_schema_for_new_columns(monkeypatch):
    df = _sample_df()
    captured = {}

    async def fake_search_datasets(**kwargs):
        return _res(response=[{"id": "DS-EXIST", "name": "domolibrary demo dataset"}])

    async def fake_get_schema(**kwargs):
        return _res(
            response={
                "tables": [
                    {
                        "columns": [
                            {"id": "1", "name": "customer_id", "type": "STRING"},
                        ]
                    }
                ]
            }
        )

    async def fake_alter_schema(**kwargs):
        captured["alter_schema"] = kwargs
        return _res()

    async def fake_create(**kwargs):
        captured["create_called"] = True
        return _res(response={"id": "SHOULD-NOT-BE-USED"})

    async def fake_stage_1(**kwargs):
        return _res(response="upload-2")

    async def fake_stage_2_df(**kwargs):
        return _res()

    async def fake_stage_3(**kwargs):
        return _res(response={"ok": True})

    async def fake_index(**kwargs):
        return _res(response={"indexed": True})

    monkeypatch.setattr(conv, "search_datasets", fake_search_datasets)
    monkeypatch.setattr(conv, "get_schema", fake_get_schema)
    monkeypatch.setattr(conv, "alter_schema", fake_alter_schema)
    monkeypatch.setattr(conv, "create", fake_create)
    monkeypatch.setattr(conv, "upload_dataset_stage_1", fake_stage_1)
    monkeypatch.setattr(conv, "upload_dataset_stage_2_df", fake_stage_2_df)
    monkeypatch.setattr(conv, "upload_dataset_stage_3", fake_stage_3)
    monkeypatch.setattr(conv, "index_dataset", fake_index)

    res = await conv.upload_dataframe(
        auth=token_auth, dataset_name="domolibrary demo dataset", df=df
    )

    assert res.dataset_id == "DS-EXIST"
    assert "create_called" not in captured
    altered_names = {
        c["name"] for c in captured["alter_schema"]["schema_obj"]["columns"]
    }
    assert altered_names == set(df.columns)


@pytest.mark.asyncio
async def test_upload_dataframe_raises_when_missing_and_no_create(monkeypatch):
    df = _sample_df()

    async def fake_search_datasets(**kwargs):
        return _res(response=[])

    monkeypatch.setattr(conv, "search_datasets", fake_search_datasets)

    with pytest.raises(DatasetNotFoundError):
        await conv.upload_dataframe(
            auth=token_auth,
            dataset_name="missing dataset",
            df=df,
            is_create_if_not_exists=False,
        )
