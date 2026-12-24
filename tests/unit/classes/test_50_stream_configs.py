import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoDataset.stream import DomoStream

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", "example"),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", "token"),
)

STREAM_ID_1 = os.environ.get("STREAM_ID_1", "stream-1")
STREAM_ID_2 = os.environ.get("STREAM_ID_2", "stream-2")
STREAM_ID_3 = os.environ.get("STREAM_ID_3", "stream-3")


@pytest.mark.unit
async def test_snowflake_typed_config_parity(token_auth=token_auth):
    """Validate Snowflake typed config parsing + conformed properties."""
    raw = {
        "id": STREAM_ID_1,
        "dataProvider": {"key": "snowflake", "name": "Snowflake"},
        "transport": {},
        "configuration": [
            {"name": "query", "type": "string", "value": "SELECT 1"},
            {"name": "databaseName", "type": "string", "value": "SA_PRD"},
            {"name": "warehouseName", "type": "string", "value": "COMPUTE_WH"},
            {"name": "schemaName", "type": "string", "value": "PUBLIC"},
        ],
    }

    stream = DomoStream.from_dict(auth=token_auth, obj=raw)

    assert stream.typed_config is not None
    assert stream.sql == "SELECT 1"
    assert stream.database == "SA_PRD"
    assert stream.warehouse == "COMPUTE_WH"
    assert stream.schema == "PUBLIC"

    exported = stream.typed_config.to_dict(return_snake_case=True, for_api=False)
    assert exported["database_name"] == "SA_PRD"
    assert exported["warehouse_name"] == "COMPUTE_WH"
    assert exported["schema_name"] == "PUBLIC"


@pytest.mark.unit
async def test_aws_athena_typed_config_parity(token_auth=token_auth):
    """Validate AWS Athena typed config parsing + conformed properties."""
    raw = {
        "id": STREAM_ID_2,
        "dataProvider": {"key": "aws-athena", "name": "AWS Athena"},
        "transport": {},
        "configuration": [
            {"name": "query", "type": "string", "value": "SELECT * FROM logs"},
            {"name": "databaseName", "type": "string", "value": "analytics"},
            {"name": "tableName", "type": "string", "value": "access_logs"},
        ],
    }

    stream = DomoStream.from_dict(auth=token_auth, obj=raw)

    assert stream.typed_config is not None
    assert stream.sql == "SELECT * FROM logs"
    assert stream.database == "analytics"
    assert stream.table == "access_logs"

    exported = stream.typed_config.to_dict(return_snake_case=True, for_api=False)
    assert exported["database_name"] == "analytics"
    assert exported["table_name"] == "access_logs"


@pytest.mark.unit
async def test_amazon_s3_assume_role_bucket_alias(token_auth=token_auth):
    """Validate bucket conformed property for Amazon S3 assume role alias."""
    raw = {
        "id": STREAM_ID_3,
        "dataProvider": {"key": "amazon-s3-assume-role", "name": "Amazon S3"},
        "transport": {},
        "configuration": [
            {
                "name": "filesDiscovery",
                "type": "string",
                "value": "s3://bucket/path",
            }
        ],
    }

    stream = DomoStream.from_dict(auth=token_auth, obj=raw)

    assert stream.typed_config is not None
    assert stream.bucket == "s3://bucket/path"

    exported = stream.typed_config.to_dict(return_snake_case=True, for_api=False)
    assert exported["files_discovery"] == "s3://bucket/path"
