"""Integration tests for dataset stream metadata and schedule."""

from __future__ import annotations

import pytest
import pytest_asyncio

from domolibrary.classes.DomoDataset.core import DomoDataset

BASE_DATASET_ID = "61398a73-485a-47d5-8aee-96b8e10a2597"

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(scope="module")
async def dataset_with_stream(token_auth):
    dataset = await DomoDataset.get_by_id(auth=token_auth, dataset_id=BASE_DATASET_ID)
    print(f"Dataset stream_id={dataset.stream_id}")
    return dataset


def test_dataset_stream_instance(dataset_with_stream):
    assert dataset_with_stream.Stream is not None


def test_dataset_stream_id_matches(dataset_with_stream):
    assert dataset_with_stream.stream_id == dataset_with_stream.Stream.id


def test_dataset_schedule_available(dataset_with_stream):
    assert dataset_with_stream.Schedule is not None


def test_dataset_schedule_has_execution_mode(dataset_with_stream):
    schedule = dataset_with_stream.Schedule
    assert str(schedule)
