r"""
Test file for DomoApplication functionality.
Updated to work with current codebase.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.routes.application as application_routes
from domolibrary.auth import token as dmda_token

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", "test-instance"),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", "test-token"),
)


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("ALPHA_ACCESS_TOKEN"),
    reason="ALPHA_ACCESS_TOKEN not set in environment",
)
async def test_alpha_auth_creation(token_auth=token_auth):
    """Test that alpha authentication can be created."""
    alpha_auth = dmda_token.DomoTokenAuth(
        domo_instance="alpha-instance",
        domo_access_token=os.environ["ALPHA_ACCESS_TOKEN"],
    )
    assert alpha_auth is not None
    assert alpha_auth.domo_instance == "alpha-instance"


@pytest.mark.asyncio
async def test_get_applications(token_auth=token_auth):
    """Test retrieving list of applications."""
    res = await application_routes.get_applications(auth=token_auth)

    assert res.is_success
    assert res.response is not None
    assert isinstance(res.response, list)

    # Find Remote Domo Stats if it exists
    rds_apps = [
        app for app in res.response if "Remote Domo Stats" in app.get("name", "")
    ]
    if rds_apps:
        print(f"Found Remote Domo Stats application: {rds_apps[0].get('name')}")

    return res.response


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("APPLICATION_ID_1"), reason="APPLICATION_ID_1 not set in environment"
)
async def test_get_application_jobs(token_auth=token_auth):
    """Test retrieving jobs for an application."""
    from domolibrary.classes.DomoApplication.Application import DomoApplication

    application_id = os.environ["APPLICATION_ID_1"]
    application = await DomoApplication.get_by_id(
        auth=token_auth,
        application_id=application_id,
    )

    jobs = await application.get_jobs()
    assert isinstance(jobs, list)
    return jobs
