"""Unit tests for DomoScheduler_Policies (instance setting built from auth).

Domo routes are mocked at the HTTP boundary (``gd.get_data`` in the route module).
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoInstanceConfig.scheduler_policies import (
    DomoScheduler_Policies,
    DomoScheduler_Policy,
    DomoScheduler_Policy_Restrictions,
)
from domolibrary.client.response import ResponseGetData

ROUTE_GET_DATA = "domolibrary.routes.instance_config.scheduler_policies.gd.get_data"


def _policy_payload(policy_id: str, name: str, connector: int, dataflow: int) -> dict:
    return {
        "createdOn": "2026-01-02T03:04:05Z",
        "id": policy_id,
        "name": name,
        "frequencies": {"connectorFrequency": connector, "dataflowFrequency": dataflow},
        "members": [{"type": "USER", "id": 42}],
    }


def _ok(payload) -> ResponseGetData:
    return ResponseGetData(status=200, response=payload, is_success=True)


@pytest.fixture
def auth() -> dmda_token.DomoTokenAuth:
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )


def test_constructs_from_auth_alone(auth):
    policies = DomoScheduler_Policies(auth=auth)

    assert policies.auth is auth
    assert policies.policies == []


async def test_get_populates_policies(auth):
    payload = [
        _policy_payload("p-1", "Hourly connectors", 60, 0),
        _policy_payload("p-2", "Daily everything", 1440, 1440),
    ]
    policies = DomoScheduler_Policies(auth=auth)

    with patch(ROUTE_GET_DATA, new_callable=AsyncMock, return_value=_ok(payload)):
        result = await policies.get()

    assert result is policies.policies
    assert [p.id for p in policies.policies] == ["p-1", "p-2"]
    assert [p.name for p in policies.policies] == [
        "Hourly connectors",
        "Daily everything",
    ]
    first = policies.policies[0]
    assert isinstance(first, DomoScheduler_Policy)
    assert (
        first.frequencies.connector_frequency
        is DomoScheduler_Policy_Restrictions.HOURLY
    )
    assert (
        first.frequencies.dataflow_frequency
        is DomoScheduler_Policy_Restrictions.NO_RESTRICTIONS
    )
    assert [(m.type, m.id) for m in first.members] == [("USER", "42")]


async def test_get_with_no_policies_leaves_empty_list(auth):
    policies = DomoScheduler_Policies(auth=auth)

    with patch(ROUTE_GET_DATA, new_callable=AsyncMock, return_value=_ok([])):
        await policies.get()

    assert policies.policies == []


async def test_upsert_without_id_creates_and_tracks_policy(auth):
    created = _policy_payload("new-1", "Fresh", 30, 15)
    policies = DomoScheduler_Policies(auth=auth)
    draft = DomoScheduler_Policy.from_dict(created)
    draft.id = None

    with patch(ROUTE_GET_DATA, new_callable=AsyncMock, return_value=_ok(created)) as m:
        result = await policies.upsert(draft)

    assert m.await_args.kwargs["method"] == "POST"
    assert result.id == "new-1"
    assert [p.id for p in policies.policies] == ["new-1"]


async def test_delete_reports_success(auth):
    policies = DomoScheduler_Policies(auth=auth)

    with patch(ROUTE_GET_DATA, new_callable=AsyncMock, return_value=_ok({})) as m:
        deleted = await policies.delete("p-1")

    assert deleted is True
    assert m.await_args.kwargs["method"] == "DELETE"
    assert m.await_args.kwargs["url"].endswith("/policies/p-1")
