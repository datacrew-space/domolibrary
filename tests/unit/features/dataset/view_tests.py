"""Integration tests validating dataset view detection and parent relationships."""

from __future__ import annotations

import pytest
import pytest_asyncio

from domolibrary.classes.DomoDataset.core import DomoDataset

BASE_DATASET_ID = "61398a73-485a-47d5-8aee-96b8e10a2597"
DATASET_VIEW_ID = "491079cb-cea7-40a8-b2d9-67b0c3f1c5f3"

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(scope="module")
async def base_dataset(token_auth):
    dataset = await DomoDataset.get_by_id(auth=token_auth, dataset_id=BASE_DATASET_ID)
    print(f"Loaded dataset {dataset.name} ({dataset.id})")
    return dataset


@pytest_asyncio.fixture(scope="module")
async def dataset_view(token_auth):
    dataset = await DomoDataset.get_by_id(auth=token_auth, dataset_id=DATASET_VIEW_ID)
    print(f"Loaded dataset view {dataset.name} ({dataset.id})")
    return dataset


@pytest_asyncio.fixture(scope="module")
async def parent_dataset(dataset_view):
    parent = await dataset_view.get_parent_dataset()
    print(f"Dataset view parent resolved to {parent.id if parent else 'None'}")
    return parent


def test_dataset_is_not_view(base_dataset):
    assert base_dataset.is_view is False


def test_dataset_view_flag(dataset_view):
    assert dataset_view.is_view is True


def test_dataset_view_parent_matches_expected(parent_dataset):
    assert parent_dataset is not None
    assert parent_dataset.id == BASE_DATASET_ID


def test_dataset_view_transport_type(dataset_view):
    assert dataset_view.transport_type is not None


def test_dataset_display_url(base_dataset):
    assert base_dataset.display_url.endswith(f"/{BASE_DATASET_ID}/details/overview")
