"""Public entity classes that used to be abstract can be constructed and fetched by ID.

Each class once lacked ``get_entity_by_id`` (and for two of them ``display_url`` or
``from_dict``), so ``Class(...)`` raised ``TypeError``. These tests build each one, mock the
route at the route boundary, and fetch it through ``get_entity_by_id``.
"""

from __future__ import annotations

import inspect
from unittest.mock import AsyncMock, MagicMock, create_autospec, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoApplication.Job_Base import DomoJob_Base
from domolibrary.classes.DomoApplication.Job_RemoteDomoStats import (
    DomoJob_RemoteDomoStats,
)
from domolibrary.classes.DomoApplication.Job_Watchdog import DomoJob_Watchdog
from domolibrary.classes.DomoDataset.pdp import DatasetPdpPolicies, PDPPolicy
from domolibrary.classes.DomoInstanceConfig.access_token import DomoAccessToken
from domolibrary.classes.DomoInstanceConfig.api_client import ApiClient
from domolibrary.classes.DomoInstanceConfig.user_attributes import UserAttribute
from domolibrary.classes.DomoIntegration import DomoIntegration
from domolibrary.client.response import ResponseGetData
from domolibrary.routes.pdp.exceptions import PDP_GET_Error


@pytest.fixture
def auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="tok"
    )


def _res(payload):
    res = MagicMock(spec=ResponseGetData)
    res.response = payload
    res.is_success = True
    return res


def _route(module: str, name: str, payload):
    return patch(f"{module}.{name}", new=AsyncMock(return_value=_res(payload)))


@pytest.mark.parametrize(
    "cls",
    [
        DomoJob_Base,
        DomoJob_RemoteDomoStats,
        DomoJob_Watchdog,
        PDPPolicy,
        DomoAccessToken,
        ApiClient,
        UserAttribute,
        DomoIntegration,
    ],
)
def test_class_is_not_abstract(cls):
    assert not inspect.isabstract(cls)


async def test_access_token_by_entity_id(auth):
    obj = {"id": "7", "name": "ci", "expires": 1767225600000, "ownerId": "u1"}
    with (
        _route("domolibrary.routes.access_token", "get_access_token_by_id", obj),
        patch.object(DomoAccessToken, "_get_owner", new=AsyncMock(return_value=None)),
    ):
        token = await DomoAccessToken.get_entity_by_id(auth=auth, entity_id="7")
    assert (token.id, token.name) == ("7", "ci")
    assert token.display_url.endswith("/admin/security/accesstokens")


async def test_api_client_by_entity_id(auth):
    obj = {
        "id": "3",
        "name": "bot",
        "clientId": "abc",
        "userId": "u1",
        "scopes": ["data"],
    }
    with (
        patch(
            "domolibrary.classes.DomoInstanceConfig.api_client.get_client_by_id",
            new=AsyncMock(return_value=_res(obj)),
        ),
        patch.object(
            ApiClient,
            "get_user_by_id",
            new=create_autospec(ApiClient.get_user_by_id, return_value=None),
        ),
    ):
        client = await ApiClient.get_entity_by_id(auth=auth, entity_id="3")
    assert (client.id, client.name, client.client_id) == ("3", "bot", "abc")


async def test_user_attribute_by_entity_id(auth):
    obj = {
        "key": "region",
        "title": "Region",
        "description": "d",
        "keyspace": "customer-defined",
        "context": "cust",
        "valueType": "STRING",
        "validator": "ANY_VALUE",
        "validatorConfiguration": {},
        "securityVoter": "FULL_VIS_ADMIN_IDP",
        "custom": True,
    }
    with _route(
        "domolibrary.routes.instance_config.user_attributes",
        "get_user_attribute_by_id",
        obj,
    ):
        attr = await UserAttribute.get_entity_by_id(auth=auth, entity_id="region")
    assert (attr.id, attr.name) == ("region", "Region")


async def test_integration_by_entity_id(auth):
    obj = {"id": "int-1", "friendlyName": "Snowflake", "engine": "SNOWFLAKE"}
    with _route(
        "domolibrary.routes.cloud_amplifier.core", "get_integration_by_id", obj
    ):
        integration = await DomoIntegration.get_entity_by_id(
            auth=auth, entity_id="int-1"
        )
    assert (integration.id, integration.friendly_name) == ("int-1", "Snowflake")
    assert integration.auth is auth
    assert "test-instance.domo.com" in integration.display_url
    assert integration.display_url.endswith("int-1")


async def test_api_client_get_by_id_calls_get_user_by_id_with_its_real_signature(auth):
    obj = {"id": "3", "name": "b", "clientId": "a", "userId": "u1", "scopes": []}
    with (
        patch(
            "domolibrary.classes.DomoInstanceConfig.api_client.get_client_by_id",
            new=AsyncMock(return_value=_res(obj)),
        ),
        patch(
            "domolibrary.classes.DomoInstanceConfig.api_client.DomoUser.get_by_id",
            new=AsyncMock(return_value=None),
        ) as get_user,
    ):
        client = await ApiClient.get_by_id(auth=auth, id="3")
    assert client.owner is None
    assert get_user.await_args.kwargs["id"] == "u1"


def _job_obj(payload: dict) -> dict:
    return {
        "jobId": "j1",
        "jobName": "job",
        "userId": "u1",
        "applicationId": "app1",
        "customerId": "c1",
        "executionTimeout": 60,
        "created": 1767225600000,
        "updated": 1767225600000,
        "executionPayload": {"metricsDatasetId": "ds1", **payload},
    }


async def test_watchdog_job_by_entity_id(auth):
    obj = _job_obj(
        {
            "domain": "other.domo.com",
            "customMessage": "m",
            "notifyEmailAddresses": [],
            "notifyGroupIds": [],
            "notifyUserIds": [],
            "webhooks": [],
            "watcherParameters": {
                "type": "custom_query",
                "entityIds": ["d1"],
                "entityType": "DATA_SOURCE",
                "sqlQuery": "SELECT 1",
            },
        }
    )
    with _route("domolibrary.routes.application", "get_application_job_by_id", obj):
        job = await DomoJob_Watchdog.get_entity_by_id(
            auth=auth, entity_id="j1", application_id="app1"
        )
    assert isinstance(job, DomoJob_Watchdog)
    assert (job.id, job.application_id) == ("j1", "app1")
    assert job.remote_instance == "other"
    assert job.display_url.endswith("/admin/apps/app1/jobs/j1")


async def test_remote_stats_job_by_entity_id(auth):
    obj = _job_obj(
        {
            "remoteInstance": "other.domo.com",
            "policies": {"DATA": "d1"},
        }
    )
    with _route("domolibrary.routes.application", "get_application_job_by_id", obj):
        job = await DomoJob_RemoteDomoStats.get_entity_by_id(
            auth=auth, entity_id="j1", application_id="app1"
        )
    assert isinstance(job, DomoJob_RemoteDomoStats)
    assert job.id == "j1"


async def test_job_by_entity_id_requires_application_id(auth):
    with pytest.raises(TypeError, match="application_id"):
        await DomoJob_Base.get_entity_by_id(auth=auth, entity_id="j1")


POLICIES = [
    {"filterGroupId": "p1", "name": "East", "dataSourceId": "ds1", "parameters": []},
    {"filterGroupId": "p2", "name": "West", "dataSourceId": "ds1", "parameters": []},
]


async def test_pdp_policy_by_entity_id_picks_the_matching_policy(auth):
    with _route("domolibrary.routes.pdp.core", "get_pdp_policies", POLICIES):
        policy = await PDPPolicy.get_entity_by_id(
            auth=auth, entity_id="p2", dataset_id="ds1"
        )
    assert (policy.id, policy.name, policy.dataset_id) == ("p2", "West", "ds1")
    assert policy.auth is auth
    assert policy.display_url.endswith("/datasources/ds1/details/overview")


async def test_pdp_policy_by_entity_id_unknown_id_raises(auth):
    with (
        _route("domolibrary.routes.pdp.core", "get_pdp_policies", POLICIES),
        pytest.raises(PDP_GET_Error),
    ):
        await PDPPolicy.get_entity_by_id(auth=auth, entity_id="nope", dataset_id="ds1")


async def test_dataset_pdp_policies_get_reads_through_the_pdp_route(auth):
    policies = DatasetPdpPolicies(parent=MagicMock(id="ds1", auth=auth))
    with _route("domolibrary.routes.pdp.core", "get_pdp_policies", POLICIES) as route:
        got = await policies.get()
    assert [p.id for p in got] == ["p1", "p2"]
    assert route.await_args.kwargs["dataset_id"] == "ds1"


WATCHDOG_OBJ = _job_obj(
    {
        "domain": "other.domo.com",
        "customMessage": "m",
        "notifyEmailAddresses": [],
        "notifyGroupIds": [],
        "notifyUserIds": [],
        "webhooks": [],
        "watcherParameters": {
            "type": "custom_query",
            "entityIds": ["d1"],
            "entityType": "DATA_SOURCE",
            "sqlQuery": "SELECT 1",
        },
    }
)
REMOTE_OBJ = _job_obj({"remoteInstance": "other.domo.com", "policies": {"DATA": "d1"}})


@pytest.mark.parametrize(
    ("cls", "obj"),
    [
        (DomoJob_Watchdog, WATCHDOG_OBJ),
        (DomoJob_RemoteDomoStats, REMOTE_OBJ),
    ],
)
async def test_job_refresh_round_trip(auth, cls, obj):
    job = cls.from_dict(obj=obj, auth=auth)
    with _route(
        "domolibrary.routes.application", "get_application_job_by_id", obj
    ) as route:
        out = await job.refresh()
    assert out is job
    assert route.await_args.kwargs["application_id"] == "app1"
    assert route.await_args.kwargs["job_id"] == "j1"


async def test_base_job_refresh_round_trip(auth):
    obj = _job_obj({})
    job = DomoJob_Base.from_dict(auth=auth, obj=obj)
    with _route("domolibrary.routes.application", "get_application_job_by_id", obj):
        assert await job.refresh() is job


async def test_pdp_policy_refresh_round_trip(auth):
    policy = PDPPolicy.from_dict(auth=auth, obj=POLICIES[0])
    with _route("domolibrary.routes.pdp.core", "get_pdp_policies", POLICIES) as route:
        assert await policy.refresh() is policy
    assert route.await_args.kwargs["dataset_id"] == "ds1"
