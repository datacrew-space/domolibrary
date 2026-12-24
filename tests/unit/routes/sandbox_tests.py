r"""
Test file for sandbox routes.
Tests sandbox repository retrieval functionality.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.routes import sandbox as sandbox_routes

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test token authentication creation."""
    auth = dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
    )
    assert auth.domo_instance is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test getting shared repositories and repository by ID."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    res = await sandbox_routes.get_shared_repos(auth=token_auth)

    assert res.is_success
    assert isinstance(res.response, list)

    if len(res.response) > 0:
        repository_id = res.response[0]["id"]

        repo_res = await sandbox_routes.get_repo_from_id(
            auth=token_auth, repository_id=repository_id
        )
        assert repo_res.is_success
        assert repo_res.response is not None
    else:
        pytest.skip("No shared repositories found for testing")
