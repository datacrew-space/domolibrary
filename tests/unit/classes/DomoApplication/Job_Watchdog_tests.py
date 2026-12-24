r"""
Test file for Watchdog job functionality.
Updated to work with current codebase.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoApplication.Job_Watchdog import (
    Watchdog_ConfigFactory,
)

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", "test-instance"),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", "test-token"),
)


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("ALPHA_ACCESS_TOKEN"), reason="ALPHA_ACCESS_TOKEN not set"
)
async def test_alpha_auth_creation(token_auth=token_auth):
    """Test that alpha authentication can be created."""
    alpha_auth = dmda_token.DomoTokenAuth(
        domo_instance="alpha-instance",
        domo_access_token=os.environ["ALPHA_ACCESS_TOKEN"],
    )
    assert alpha_auth is not None


@pytest.mark.asyncio
async def test_watchdog_config_factory(token_auth=token_auth):
    """Test Watchdog config factory for custom query."""
    obj = {
        "entityIds": [
            "58f043be-1a30-4a74-ac77-4762291e0d70",
            "fdf2af02-71bf-43c1-bc68-68f9348e62e1",
        ],
        "type": "custom_query",
        "entityType": "DATA_SOURCE",
        "sqlQuery": "SELECT * FROM TABLE",
    }

    config = Watchdog_ConfigFactory[obj["type"].upper()].value.from_dict(obj)

    assert config is not None
    result_dict = config.to_dict()
    assert result_dict is not None
    assert "entityIds" in result_dict or "entity_ids" in result_dict
    return config


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("APPLICATION_ID_1") or not os.getenv("JOB_ID_1"),
    reason="APPLICATION_ID_1 and JOB_ID_1 required for job execution test",
)
async def test_job_execution(token_auth=token_auth):
    """Test executing a watchdog job."""
    from domolibrary.classes.DomoApplication.Job import DomoJob

    application_id = os.environ["APPLICATION_ID_1"]
    job_id = os.environ["JOB_ID_1"]

    job = await DomoJob.get_by_id(
        auth=token_auth,
        application_id=application_id,
        job_id=job_id,
    )

    # Execute the job
    result = await job.execute()
    assert result is not None
    return result
