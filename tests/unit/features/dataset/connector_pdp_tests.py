"""Integration tests for dataset connector metadata and PDP helpers."""

from __future__ import annotations

import pytest
import pytest_asyncio

from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.classes.DomoDataset.pdp import (
    PDPOperator,
    PdpParameter,
    PDPParameterType,
)

BASE_DATASET_ID = "61398a73-485a-47d5-8aee-96b8e10a2597"

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(scope="module")
async def dataset(token_auth):
    dataset = await DomoDataset.get_by_id(auth=token_auth, dataset_id=BASE_DATASET_ID)
    print(f"Connector dataset loaded: {dataset.name}")
    return dataset


def test_dataset_transport_type_available(dataset):
    assert dataset.transport_type is not None


def test_dataset_account_property_is_available(dataset):
    assert hasattr(dataset, "Account")


def test_dataset_pdp_manager_initialized(dataset):
    assert dataset.PDP is not None


def test_dataset_pdp_policy_list_accessible(dataset):
    assert isinstance(dataset.PDP.policies, list)


def test_pdp_parameter_round_trip():
    parameter = PdpParameter(
        parent=None,
        column_name="instance",
        column_values=["sandbox-instance"],
        operator=PDPOperator.EQUALS,
        parameter_type=PDPParameterType.COLUMN,
    )
    round_trip = parameter.to_api_dict()
    assert round_trip["columnName"] == "instance"
    assert round_trip["values"] == ["sandbox-instance"]
    assert round_trip["operator"] == PDPOperator.EQUALS.value
