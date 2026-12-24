"""Offline tests for the Sandbox lifecycle routes (issue #1543).

Pin the wire shape of each new route: URL, method, and body. The request
shapes mirror the Postman "Sandbox" folder examples (the Postman register); response shapes for the two
search endpoints are unverified (candidate list keys), so these tests pin
only what we control -- the outgoing request -- not Domo's response.

The paginated search routes go through ``gd.looper``, which looks up
``get_data`` at call time, so monkeypatching ``gd.get_data`` covers them.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.client import get_data as gd
from domolibrary.client.response import ResponseGetData
from domolibrary.models.sandbox import (
    CommitCreate,
    ContentMapping,
    InstanceAliasUpdate,
    PromoteAndSeedRequest,
    RepositoryPermissionUpdate,
)
from domolibrary.routes import sandbox as sandbox_routes

token_auth = dmda_token.DomoTokenAuth(
    domo_instance="test-instance", domo_access_token="t"
)

_BASE = "https://test-instance.domo.com/api/version/v1"


def _ok(response=None) -> ResponseGetData:
    return ResponseGetData(
        status=200, response=response if response is not None else {}, is_success=True
    )


def _fake(calls: list, response=None):
    async def fake(**kwargs):
        calls.append(kwargs)
        return _ok(response)

    return fake


# ---------------------------------------------------------------------------
# GET routes
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_instances_hits_authorizations_with_limit_param(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response=[]))

    await sandbox_routes.get_instances(auth=token_auth, limit=100)

    assert calls[0]["method"] == "GET"
    assert calls[0]["url"] == f"{_BASE}/authorizations"
    assert calls[0]["params"] == {"limit": 100}


@pytest.mark.asyncio
async def test_get_instance_access_hits_repo_access(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response=[]))

    await sandbox_routes.get_instance_access(auth=token_auth, repository_id="repo-1")

    assert calls[0]["method"] == "GET"
    assert calls[0]["url"] == f"{_BASE}/repositories/repo-1/access"


@pytest.mark.asyncio
async def test_get_commit_requests_hits_repo_commit_requests(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response=[]))

    await sandbox_routes.get_commit_requests(auth=token_auth, repository_id="repo-1")

    assert calls[0]["url"] == f"{_BASE}/repositories/repo-1/commitRequests"


@pytest.mark.asyncio
async def test_get_commits_hits_repo_commits(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response=[]))

    await sandbox_routes.get_commits(auth=token_auth, repository_id="repo-1")

    assert calls[0]["url"] == f"{_BASE}/repositories/repo-1/commits"


@pytest.mark.asyncio
async def test_get_repo_permissions_hits_repo_permissions(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response=[]))

    await sandbox_routes.get_repo_permissions(auth=token_auth, repository_id="repo-1")

    assert calls[0]["url"] == f"{_BASE}/repositories/repo-1/permissions"


# ---------------------------------------------------------------------------
# POST routes with pydantic models
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_commit_from_model_sends_camelcase_and_pusher_event_id(
    monkeypatch,
):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={}))

    await sandbox_routes.create_commit(
        auth=token_auth,
        repository_id="repo-1",
        commit=CommitCreate(summary="add cards", hidden=True),
    )

    assert calls[0]["method"] == "POST"
    assert calls[0]["url"] == f"{_BASE}/repositories/repo-1/commitRequests"
    body = calls[0]["body"]
    assert body["summary"] == "add cards"
    assert body["hidden"] is True
    assert body["pusherEventId"]  # fresh uuid injected


@pytest.mark.asyncio
async def test_create_commit_from_raw_dict_passes_through(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={}))

    raw = {"summary": "raw", "hidden": False, "pusherEventId": "fixed-id"}
    await sandbox_routes.create_commit(
        auth=token_auth, repository_id="repo-1", commit=raw
    )

    assert calls[0]["body"] == raw


@pytest.mark.asyncio
async def test_promote_and_seed_builds_mapping_body(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={}))

    request = PromoteAndSeedRequest(
        commit_id="c-1",
        mapping=[
            ContentMapping(
                mapping_id="m-1",
                deploy_object_id="d-1",
                repository_object_id="r-1",
                content_type="DATASET",
                link=False,
            )
        ],
    )
    await sandbox_routes.promote_and_seed(
        auth=token_auth,
        repository_id="repo-1",
        deployment_id="dep-1",
        request=request,
    )

    assert (
        calls[0]["url"]
        == f"{_BASE}/repositories/repo-1/deployments/dep-1/promoteAndSeed"
    )
    body = calls[0]["body"]
    assert body["commitId"] == "c-1"
    assert body["mapping"][0]["contentType"] == "DATASET"
    assert body["mapping"][0]["deployObjectId"] == "d-1"
    assert body["pusherEventId"]


@pytest.mark.asyncio
async def test_update_repo_permissions_wraps_updates_and_blanks_unused_id(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={}))

    await sandbox_routes.update_repo_permissions(
        auth=token_auth,
        repository_id="repo-1",
        updates=[RepositoryPermissionUpdate(user_id="3179246645", permission="NONE")],
    )

    assert calls[0]["url"] == f"{_BASE}/repositories/repo-1/permissions"
    updates = calls[0]["body"]["repositoryPermissionUpdates"]
    assert updates[0]["userId"] == "3179246645"
    assert updates[0]["groupId"] == ""  # blank, not None, per Postman example
    assert updates[0]["permission"] == "NONE"


@pytest.mark.asyncio
async def test_update_instance_alias_sends_camelcase_body(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={}))

    await sandbox_routes.update_instance_alias(
        auth=token_auth,
        alias_update=InstanceAliasUpdate(aliased_domain="test.domo.com", alias="test"),
    )

    assert calls[0]["url"] == f"{_BASE}/authorizations/aliases"
    assert calls[0]["body"] == {"aliasedDomain": "test.domo.com", "alias": "test"}


@pytest.mark.asyncio
async def test_update_repo_instance_access_sends_bare_domain_list(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={}))

    domains = ["sub1.domain1.tld", "sub2.domain1.tld"]
    await sandbox_routes.update_repo_instance_access(
        auth=token_auth, repository_id="repo-1", domains=domains
    )

    # Postman lists the path without the slash (/repositories{id}/access);
    # the route sends the corrected path.
    assert calls[0]["url"] == f"{_BASE}/repositories/repo-1/access"
    assert calls[0]["body"] == domains


# ---------------------------------------------------------------------------
# Paginated search routes (via gd.looper -> get_data)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_search_commit_history_posts_top_level_offset(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={"commitRequests": []}))

    await sandbox_routes.search_commit_history(auth=token_auth)

    assert calls[0]["method"] == "POST"
    assert calls[0]["url"] == f"{_BASE}/commitRequests/search"
    # offset/limit at the TOP LEVEL of the body (no "query" wrapper),
    # per the Postman example -- unverified against a live instance.
    assert "offset" in calls[0]["body"]
    assert "limit" in calls[0]["body"]
    assert "query" not in calls[0]["body"]


@pytest.mark.asyncio
async def test_search_promotion_history_posts_top_level_offset(monkeypatch):
    calls: list = []
    monkeypatch.setattr(gd, "get_data", _fake(calls, response={"promotions": []}))

    await sandbox_routes.search_promotion_history(auth=token_auth)

    assert calls[0]["url"] == f"{_BASE}/promotions/search"
    assert "offset" in calls[0]["body"]
    assert "query" not in calls[0]["body"]


# ---------------------------------------------------------------------------
# Error paths
# ---------------------------------------------------------------------------


def _err(status=404):
    return ResponseGetData(
        status=status, response={"message": "boom"}, is_success=False
    )


@pytest.mark.asyncio
async def test_get_routes_raise_sandbox_get_error_on_failure(monkeypatch):
    from domolibrary.routes.sandbox import Sandbox_GET_Error

    async def failing(**kwargs):
        return _err()

    monkeypatch.setattr(gd, "get_data", failing)

    with pytest.raises(Sandbox_GET_Error):
        await sandbox_routes.get_instances(auth=token_auth)

    with pytest.raises(Sandbox_GET_Error):
        await sandbox_routes.get_repo_permissions(
            auth=token_auth, repository_id="repo-1"
        )


@pytest.mark.asyncio
async def test_post_routes_raise_sandbox_crud_error_on_failure(monkeypatch):
    from domolibrary.routes.sandbox import Sandbox_CRUD_Error

    async def failing(**kwargs):
        return _err(400)

    monkeypatch.setattr(gd, "get_data", failing)

    with pytest.raises(Sandbox_CRUD_Error):
        await sandbox_routes.create_commit(
            auth=token_auth,
            repository_id="repo-1",
            commit=CommitCreate(summary="x"),
        )

    with pytest.raises(Sandbox_CRUD_Error):
        await sandbox_routes.update_repo_instance_access(
            auth=token_auth, repository_id="repo-1", domains=["a.b.c"]
        )


# ---------------------------------------------------------------------------
# Model serialization
# ---------------------------------------------------------------------------


def test_commit_create_to_body_is_camelcase_with_uuid():
    body = CommitCreate(summary="s").to_body()
    assert set(body) == {"summary", "hidden", "pusherEventId"}
    assert body["hidden"] is False


def test_repository_permission_update_blanks_unused_ids():
    body = RepositoryPermissionUpdate(group_id="g-1", permission="READ").to_body()
    assert body["userId"] == ""
    assert body["groupId"] == "g-1"


def test_instance_alias_update_to_body():
    body = InstanceAliasUpdate(aliased_domain="test.domo.com", alias="test").to_body()
    assert body == {"aliasedDomain": "test.domo.com", "alias": "test"}
