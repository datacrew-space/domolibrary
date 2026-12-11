"""
AppDb Route Functions

This module provides functions for managing Domo AppDb datastores, collections, and documents.
The functionality is organized into logical submodules.

Submodules:
    exceptions: Exception classes for AppDb operations
    datastores: Datastore management functions
    collections: Collection management functions
    documents: Document management functions

Exception Classes:
    AppDb_GET_Error: Raised when AppDb retrieval operations fail
    SearchAppDbNotFoundError: Raised when AppDb search returns no results
    AppDb_CRUD_Error: Raised when AppDb create/update/delete operations fail

Datastore Functions:
    get_datastores: Retrieve all datastores
    get_datastore_by_id: Retrieve a specific datastore by ID
    get_collections_from_datastore: Get collections from a specific datastore
    create_datastore: Create a new datastore

Collection Functions:
    create_collection: Create a new collection in a datastore
    get_collections: Retrieve all collections
    get_collection_by_id: Retrieve a specific collection by ID
    modify_collection_permissions: Modify collection permissions

Document Functions:
    get_documents_from_collection: Get documents from a collection
    get_collection_document_by_id: Get a specific document by ID
    create_document: Create a new document in a collection
    update_document: Update an existing document

Enums:
    Collection_Permission_Enum: Permissions for collection access
"""

# Import all functions and classes for backward compatibility
from .collections import (
    Collection_Permission_Enum,
    create_collection,
    create_collection_and_datastore,
    delete_collection,
    check_user_edit_permission,
    get_collection_by_id,
    get_collection_permissions,
    get_collections,
    modify_collection_permissions,
    remove_collection_access,
    search_collections,
    set_single_collection_permission,
    update_collection,
    validate_collection,
)
from .datastores import (
    create_datastore,
    delete_datastore,
    get_collections_from_datastore,
    get_datastore_cards,
    get_datastore_by_id,
    get_datastores,
    update_datastore,
)
from .documents import (
    create_document,
    create_documents_bulk,
    delete_document,
    delete_documents_bulk,
    download_documents,
    get_collection_document_by_id,
    get_documents_from_collection,
    import_documents,
    update_document,
    update_documents_bulk,
    upsert_documents_bulk,
)
from .exceptions import (
    AppDb_CRUD_Error,
    AppDb_GET_Error,
    SearchAppDbNotFoundError,
)

__all__ = [
    "AppDb_CRUD_Error",
    # Exception classes
    "AppDb_GET_Error",
    "Collection_Permission_Enum",
    "SearchAppDbNotFoundError",
    "check_user_edit_permission",
    # Collection functions
    "create_collection",
    "create_collection_and_datastore",
    "create_datastore",
    "create_document",
    "create_documents_bulk",
    "delete_collection",
    "delete_datastore",
    "delete_document",
    "delete_documents_bulk",
    "download_documents",
    "get_collection_by_id",
    "get_collection_document_by_id",
    "get_collection_permissions",
    "get_collections",
    "get_collections_from_datastore",
    "get_datastore_by_id",
    "get_datastore_cards",
    # Datastore functions
    "get_datastores",
    # Document functions
    "get_documents_from_collection",
    "import_documents",
    "modify_collection_permissions",
    "remove_collection_access",
    "search_collections",
    "set_single_collection_permission",
    "update_collection",
    "update_datastore",
    "update_document",
    "update_documents_bulk",
    "upsert_documents_bulk",
    "validate_collection",
]
