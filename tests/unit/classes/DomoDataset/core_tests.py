r"""
Test file for DomoDataset class and DomoDatasets manager.
Tests dataset CRUD operations, data queries, schema management, and manager operations.
"""

import os
from unittest.mock import AsyncMock

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.classes.DomoDataset.manager import DomoDatasets
from domolibrary.client.context import RouteContext
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import dataset as dataset_routes
from domolibrary.routes.dataset import core as dataset_routes_core
from domolibrary.routes.dataset.exceptions import (
    Dataset_GET_Error,
    DatasetNotFoundError,
)

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

# Test data from environment
TEST_DATASET_ID = os.environ.get("DATASET_ID_1")


# ============================================================================
# DomoDataset Entity Tests
# ============================================================================


@pytest.mark.asyncio
async def test_dataset_get_by_id_success(token_auth=token_auth):
    """Test successful retrieval of dataset by ID."""
    if not TEST_DATASET_ID:
        pytest.skip("DATASET_ID_1 not set in environment")

    dataset = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=TEST_DATASET_ID,
    )

    assert dataset is not None
    assert isinstance(dataset, DomoDataset)
    assert dataset.id == TEST_DATASET_ID
    assert dataset.auth.domo_instance == token_auth.domo_instance
    assert dataset.name is not None


@pytest.mark.asyncio
async def test_dataset_get_by_id_with_context(token_auth=token_auth):
    """Test get_by_id accepts and uses RouteContext."""
    if not TEST_DATASET_ID:
        pytest.skip("DATASET_ID_1 not set in environment")

    context = RouteContext(
        debug_api=True,
        log_level="INFO",
    )

    dataset = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=TEST_DATASET_ID,
        context=context,
    )

    assert dataset is not None
    assert dataset.id == TEST_DATASET_ID


@pytest.mark.asyncio
async def test_dataset_get_by_id_caching(token_auth=token_auth):
    """Test caching behavior with use_cache and invalidate_cache."""
    if not TEST_DATASET_ID:
        pytest.skip("DATASET_ID_1 not set in environment")

    # First call with caching enabled
    context1 = RouteContext(use_cache=True)
    dataset1 = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=TEST_DATASET_ID,
        context=context1,
    )

    # Second call should use cache
    dataset2 = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=TEST_DATASET_ID,
        context=context1,
    )

    assert dataset1.id == dataset2.id
    assert dataset1.name == dataset2.name

    # Test cache invalidation
    context2 = RouteContext(use_cache=True, invalidate_cache=True)
    dataset3 = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=TEST_DATASET_ID,
        context=context2,
    )

    assert dataset3.id == TEST_DATASET_ID


@pytest.mark.asyncio
async def test_dataset_get_by_id_invalid_id(token_auth=token_auth):
    """Test get_by_id raises appropriate error for invalid ID."""
    with pytest.raises((Dataset_GET_Error, DatasetNotFoundError)) as exc_info:
        await DomoDataset.get_by_id(
            auth=token_auth,
            dataset_id="invalid-dataset-id-12345",
        )

    assert exc_info.value.entity_id == "invalid-dataset-id-12345"


@pytest.mark.asyncio
async def test_dataset_get_by_id_return_raw(token_auth=token_auth):
    """Test return_raw parameter returns ResponseGetData."""
    if not TEST_DATASET_ID:
        pytest.skip("DATASET_ID_1 not set in environment")

    res = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=TEST_DATASET_ID,
        return_raw=True,
    )

    assert isinstance(res, ResponseGetData)
    assert res.is_success


@pytest.mark.asyncio
async def test_dataset_from_dict(token_auth=token_auth):
    """Test from_dict classmethod creates dataset instance."""
    test_obj = {
        "id": "test-dataset-123",
        "name": "Test Dataset",
        "dataProviderType": "UPLOAD",
        "displayType": "TABLE",
        "description": "Test description",
    }

    dataset = DomoDataset.from_dict(auth=token_auth, obj=test_obj)

    assert dataset is not None
    assert isinstance(dataset, DomoDataset)
    assert dataset.id == "test-dataset-123"
    assert dataset.name == "Test Dataset"
    assert dataset.auth.domo_instance == token_auth.domo_instance


@pytest.mark.asyncio
async def test_dataset_display_url(token_auth=token_auth):
    """Test display_url property generates correct URL."""
    if not TEST_DATASET_ID:
        pytest.skip("DATASET_ID_1 not set in environment")

    dataset = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=TEST_DATASET_ID,
    )

    url = dataset.display_url
    assert url is not None
    assert token_auth.domo_instance in url
    assert dataset.id in url
    assert "/datasources/" in url


@pytest.mark.asyncio
async def test_dataset_properties(token_auth=token_auth):
    """Test dataset properties are accessible."""
    if not TEST_DATASET_ID:
        pytest.skip("DATASET_ID_1 not set in environment")

    dataset = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=TEST_DATASET_ID,
    )

    # Test basic properties
    assert hasattr(dataset, "id")
    assert hasattr(dataset, "name")
    assert hasattr(dataset, "data_provider_type")
    assert hasattr(dataset, "display_type")

    # Test subentity properties
    assert hasattr(dataset, "Data")
    assert hasattr(dataset, "Schema")
    assert hasattr(dataset, "Tags")


@pytest.mark.asyncio
async def test_dataset_error_propagation(token_auth=token_auth):
    """Test class method propagates route errors correctly."""
    with pytest.raises((Dataset_GET_Error, DatasetNotFoundError)):
        await DomoDataset.get_by_id(
            auth=token_auth,
            dataset_id="nonexistent-dataset-99999",
        )


# ============================================================================
# DomoDatasets Manager Tests
# ============================================================================


@pytest.mark.asyncio
async def test_datasets_manager_get(token_auth=token_auth):
    """Test DomoDatasets.get() retrieves list of datasets."""
    datasets_manager = DomoDatasets(auth=token_auth)

    datasets = await datasets_manager.get(maximum=5)

    assert datasets is not None
    assert isinstance(datasets, list)
    assert len(datasets) <= 5

    if len(datasets) > 0:
        assert isinstance(datasets[0], DomoDataset)
        assert datasets[0].auth.domo_instance == token_auth.domo_instance


@pytest.mark.asyncio
async def test_datasets_manager_get_with_search(token_auth=token_auth):
    """Test DomoDatasets.get() with search_text parameter."""
    datasets_manager = DomoDatasets(auth=token_auth)

    # Search for datasets (may return empty list)
    datasets = await datasets_manager.get(search_text="test", maximum=10)

    assert datasets is not None
    assert isinstance(datasets, list)
    assert len(datasets) <= 10


@pytest.mark.asyncio
async def test_datasets_manager_get_with_context(token_auth=token_auth):
    """Test DomoDatasets.get() accepts and uses RouteContext."""
    datasets_manager = DomoDatasets(auth=token_auth)

    context = RouteContext(
        debug_api=True,
        log_level="INFO",
    )

    datasets = await datasets_manager.get(
        maximum=5,
        context=context,
    )

    assert datasets is not None
    assert isinstance(datasets, list)


@pytest.mark.asyncio
async def test_datasets_manager_get_caching(token_auth=token_auth):
    """Test DomoDatasets.get() respects caching parameters."""
    datasets_manager = DomoDatasets(auth=token_auth)

    # First call
    context1 = RouteContext(use_cache=True)
    datasets1 = await datasets_manager.get(
        maximum=5,
        context=context1,
    )

    # Second call should use cache
    datasets2 = await datasets_manager.get(
        maximum=5,
        context=context1,
    )

    assert len(datasets1) == len(datasets2)


@pytest.mark.asyncio
async def test_datasets_manager_get_return_raw(token_auth=token_auth):
    """Test DomoDatasets.get() with return_raw parameter."""
    datasets_manager = DomoDatasets(auth=token_auth)

    res = await datasets_manager.get(
        maximum=5,
        return_raw=True,
    )

    assert isinstance(res, ResponseGetData)
    assert res.is_success


@pytest.mark.asyncio
async def test_datasets_manager_get_with_data_provider_type(
    monkeypatch, token_auth=token_auth
):
    """Test DomoDatasets.get() forwards the dataset provider filter."""
    datasets_manager = DomoDatasets(auth=token_auth)

    captured_kwargs = {}

    async def fake_search_datasets(**kwargs):
        captured_kwargs.update(kwargs)
        return ResponseGetData(status=200, response=[], is_success=True)

    monkeypatch.setattr(
        dataset_routes_core,
        "search_datasets",
        AsyncMock(side_effect=fake_search_datasets),
    )

    res = await datasets_manager.get(
        maximum=5,
        data_provider_type="DomoStats",
        return_raw=True,
    )

    assert isinstance(res, ResponseGetData)
    assert captured_kwargs["data_provider_type"] == "DomoStats"


@pytest.mark.asyncio
async def test_datasets_manager_search(token_auth=token_auth):
    """Test DomoDatasets.search() method."""
    datasets_manager = DomoDatasets(auth=token_auth)

    datasets = await datasets_manager.search(
        search_text="test",
        maximum=10,
    )

    assert datasets is not None
    assert isinstance(datasets, list)


@pytest.mark.asyncio
async def test_datasets_manager_search_with_context(token_auth=token_auth):
    """Test DomoDatasets.search() with context parameters."""
    datasets_manager = DomoDatasets(auth=token_auth)

    datasets = await datasets_manager.search(
        search_text="test",
        maximum=10,
        debug_api=False,
    )

    assert datasets is not None
    assert isinstance(datasets, list)
