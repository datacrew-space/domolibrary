r"""
Test file for DomoJob class.
Tests application job retrieval and operations.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoApplication.Job import DomoJob
from domolibrary.client.context import RouteContext
from domolibrary.routes.application import (
    Application_GET_Error,
)

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

TEST_APPLICATION_ID = os.environ.get("APPLICATION_ID_1")
TEST_JOB_ID = os.environ.get("JOB_ID_1")


@pytest.mark.asyncio
async def test_job_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of job by ID."""
    if not TEST_APPLICATION_ID or not TEST_JOB_ID:
        pytest.skip("APPLICATION_ID_1 or JOB_ID_1 not set in environment")

    job = await DomoJob.get_by_id(
        auth=token_auth,
        application_id=TEST_APPLICATION_ID,
        job_id=TEST_JOB_ID,
    )

    assert job is not None
    assert isinstance(job, DomoJob)
    assert job.id == TEST_JOB_ID
    assert job.auth.domo_instance == token_auth.domo_instance


@pytest.mark.asyncio
async def test_job_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_APPLICATION_ID or not TEST_JOB_ID:
        pytest.skip("APPLICATION_ID_1 or JOB_ID_1 not set in environment")

    context = RouteContext(debug_api=True, log_level="INFO")
    job = await DomoJob.get_by_id(
        auth=token_auth,
        application_id=TEST_APPLICATION_ID,
        job_id=TEST_JOB_ID,
        context=context,
    )

    assert job is not None


@pytest.mark.asyncio
async def test_job_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior."""
    if not TEST_APPLICATION_ID or not TEST_JOB_ID:
        pytest.skip("APPLICATION_ID_1 or JOB_ID_1 not set in environment")

    context1 = RouteContext(use_cache=True)
    job1 = await DomoJob.get_by_id(
        auth=token_auth,
        application_id=TEST_APPLICATION_ID,
        job_id=TEST_JOB_ID,
        context=context1,
    )

    job2 = await DomoJob.get_by_id(
        auth=token_auth,
        application_id=TEST_APPLICATION_ID,
        job_id=TEST_JOB_ID,
        context=context1,
    )

    assert job1.id == job2.id


@pytest.mark.asyncio
async def test_job_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises(Application_GET_Error):
        await DomoJob.get_by_id(
            auth=token_auth,
            application_id="invalid-app-id",
            job_id="invalid-job-id",
        )
