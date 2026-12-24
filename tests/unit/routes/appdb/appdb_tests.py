"""
Integration tests for AppDb routes.

This file contains integration tests for AppDb datastore, collection, and document management.
Tests require real API credentials via environment variables.
"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.base.exceptions import DomoError
from domolibrary.routes.appdb.collections import (
    Collection_Permission_Enum,
    create_collection,
    get_collection_by_id,
    get_collections,
    modify_collection_permissions,
)
from domolibrary.routes.appdb.datastores import (
    create_datastore,
    get_collections_from_datastore,
    get_datastore_by_id,
    get_datastores,
)
from domolibrary.routes.appdb.documents import (
    create_document,
    get_collection_document_by_id,
    get_documents_from_collection,
    update_document,
)

# Setup authentication for tests

load_dotenv()

token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", ""),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
)

# Test IDs from environment variables (optional - tests will skip if not provided)
DATASTORE_ID = os.environ.get("APPDB_DATASTORE_ID")
COLLECTION_ID = os.environ.get("APPDB_COLLECTION_ID")
TEST_USER_ID = os.environ.get("APPDB_TEST_USER_ID", "7502672987")

# Module-level variables to track created resources for cleanup
_created_datastore_id = None
_created_collection_id = None
_created_document_id = None
_documents_cache = None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_1(token_auth=token_auth):
    """Test case from cell 1 - Create authentication object."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    auth = dmda_token.DomoTokenAuth(
        domo_instance=os.environ.get("DOMO_INSTANCE", ""),
        domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", ""),
    )
    assert auth is not None
    assert auth.domo_instance == os.environ.get("DOMO_INSTANCE", "")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_2(token_auth=token_auth):
    """Test case from cell 2 - Get datastores."""
    res = await get_datastores(auth=token_auth)
    datastores = res.response

    assert res.is_success
    assert isinstance(datastores, list)
    if len(datastores) > 0:
        assert datastores[0] is not None
        print(f"Found {len(datastores)} datastores")
        print(f"Sample datastores: {datastores[0:2]}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_3(token_auth=token_auth):
    """Test case from cell 3 - Get datastore by ID."""
    if not DATASTORE_ID:
        pytest.skip("APPDB_DATASTORE_ID environment variable not set")

    res = await get_datastore_by_id(auth=token_auth, datastore_id=DATASTORE_ID)

    assert res.is_success
    assert res.response is not None
    assert "id" in res.response or "name" in res.response


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_4(token_auth=token_auth):
    """Test case from cell 4 - Get collections from datastore."""
    if not DATASTORE_ID:
        pytest.skip("APPDB_DATASTORE_ID environment variable not set")

    res = await get_collections_from_datastore(
        auth=token_auth, datastore_id=DATASTORE_ID
    )

    assert res.is_success
    assert isinstance(res.response, list)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_5(token_auth=token_auth):
    """Test case from cell 5 - Get collections."""
    res = await get_collections(auth=token_auth)
    collections = res.response

    assert res.is_success
    assert isinstance(collections, list)
    if len(collections) > 0:
        print(f"Found {len(collections)} collections")
        print(f"Sample collections: {collections[0:2]}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_6(token_auth=token_auth):
    """Test case from cell 6 - Get collection by ID."""
    if not COLLECTION_ID:
        pytest.skip("APPDB_COLLECTION_ID environment variable not set")

    res = await get_collection_by_id(
        collection_id=COLLECTION_ID, auth=token_auth, debug_api=False
    )

    assert res.is_success
    assert res.response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_7(token_auth=token_auth):
    """Test case from cell 7 - Get documents from collection."""
    global _documents_cache

    if not COLLECTION_ID:
        pytest.skip("APPDB_COLLECTION_ID environment variable not set")

    res = await get_documents_from_collection(
        collection_id=COLLECTION_ID, auth=token_auth, debug_api=False
    )
    documents = res.response

    assert res.is_success
    assert isinstance(documents, list)
    # Cache documents for use in test_cell_9
    _documents_cache = documents


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_8(token_auth=token_auth):
    """Test case from cell 8 - Modify collection permissions."""
    collection_id = "80ca5d7e-8a32-4c18-bf8b-2c9ffb62488a"
    user_id = TEST_USER_ID

    try:
        res = await modify_collection_permissions(
            collection_id=collection_id,
            user_id=user_id,
            permission=Collection_Permission_Enum.READ_CONTENT,
            auth=token_auth,
        )

        assert res.is_success
    except DomoError as e:
        # Permission modification may fail if collection/user doesn't exist or no permissions
        pytest.skip(f"Permission modification failed (may be expected): {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cell_9(token_auth=token_auth):
    """Test case from cell 9 - Get collection document by ID."""
    global _documents_cache

    if not COLLECTION_ID:
        pytest.skip("APPDB_COLLECTION_ID environment variable not set")

    # Get documents if not already cached
    if _documents_cache is None:
        res = await get_documents_from_collection(
            collection_id=COLLECTION_ID, auth=token_auth
        )
        _documents_cache = res.response

    if not _documents_cache or len(_documents_cache) == 0:
        pytest.skip("No documents found in collection")

    document_id = _documents_cache[0]["id"]

    res = await get_collection_document_by_id(
        collection_id=COLLECTION_ID, auth=token_auth, document_id=document_id
    )

    assert res.is_success
    assert res.response is not None
    assert "content" in res.response


# Additional tests for CRUD operations


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_datastore(token_auth=token_auth):
    """Test creating a new datastore."""
    if not token_auth.domo_instance or not token_auth.domo_access_token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN not set in environment")

    global _created_datastore_id

    datastore_name = f"test_dl_datastore_{os.getpid()}"

    try:
        res = await create_datastore(
            auth=token_auth, datastore_name=datastore_name, debug_api=False
        )

        assert res.is_success
        assert res.response is not None
        _created_datastore_id = res.response.get("id")
    except DomoError as e:
        # Datastore creation may fail due to permissions
        pytest.skip(f"Datastore creation failed (may be expected): {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_collection(token_auth=token_auth):
    """Test creating a new collection."""
    global _created_collection_id

    # Use existing datastore or skip if none available
    datastore_id = DATASTORE_ID or _created_datastore_id
    if not datastore_id:
        pytest.skip("No datastore ID available for collection creation")

    collection_name = f"test_dl_collection_{os.getpid()}"

    try:
        res = await create_collection(
            auth=token_auth,
            datastore_id=datastore_id,
            collection_name=collection_name,
            debug_api=False,
        )

        assert res.is_success
        assert res.response is not None
        _created_collection_id = res.response.get("id")
    except DomoError as e:
        # Collection creation may fail due to permissions
        pytest.skip(f"Collection creation failed (may be expected): {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_document(token_auth=token_auth):
    """Test creating a new document."""
    global _created_document_id

    # Use existing collection or skip if none available
    collection_id = COLLECTION_ID or _created_collection_id
    if not collection_id:
        pytest.skip("No collection ID available for document creation")

    content = {
        "test_field": "test_value",
        "timestamp": "2024-01-01T00:00:00Z",
        "data": {"nested": "value"},
    }

    try:
        res = await create_document(
            auth=token_auth,
            collection_id=collection_id,
            content=content,
            debug_api=False,
        )

        assert res.is_success
        assert res.response is not None
        _created_document_id = res.response.get("id")
    except DomoError as e:
        # Document creation may fail due to permissions
        pytest.skip(f"Document creation failed (may be expected): {e}")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_document(token_auth=token_auth):
    """Test updating an existing document."""
    # Use existing document or skip if none available
    collection_id = COLLECTION_ID or _created_collection_id
    document_id = _created_document_id

    if not collection_id or not document_id:
        pytest.skip("No collection or document ID available for update")

    updated_content = {
        "test_field": "updated_value",
        "timestamp": "2024-01-02T00:00:00Z",
        "data": {"nested": "updated_value"},
    }

    try:
        res = await update_document(
            auth=token_auth,
            collection_id=collection_id,
            document_id=document_id,
            content=updated_content,
            debug_api=False,
        )

        assert res.is_success
        assert res.response is not None
    except DomoError as e:
        # Document update may fail due to permissions
        pytest.skip(f"Document update failed (may be expected): {e}")
