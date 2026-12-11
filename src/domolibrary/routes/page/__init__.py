"""
Page Route Functions

This module provides functions for managing Domo pages including retrieval,
layout management, access control, and sharing operations.

The module is organized into functional areas:
- core: Basic page retrieval and definition functions
- access: Access control and permissions functions
- crud: Layout management, locks, and ownership functions
- exceptions: All page-related exception classes

Functions:
    get_pages_adminsummary: Retrieve all pages visible to the user
    get_page_by_id: Retrieve a specific page by ID
    get_page_definition: Retrieve detailed page definition
    get_page_layout: Retrieve page layout configuration
    get_page_access_test: Test page access permissions
    get_page_access_list: Retrieve page access list with users and groups
    update_page_layout: Update page layout configuration
    put_writelock: Set write lock on a page layout
    delete_writelock: Remove write lock from a page layout
    add_page_owner: Add owners to pages

Classes:
    PageAccess: Page sharing permissions enum

Exception Classes:
    Page_GET_Error: Raised when page retrieval fails
    SearchPageNotFoundError: Raised when page search returns no results
    Page_CRUD_Error: Raised when page create/update/delete operations fail
    PageSharing_Error: Raised when page sharing operations fail
"""

from .access import (
    PageAccess,
    add_page_owner,
    get_page_access_list,
    get_page_access_test,
)
from .core import (
    get_page_by_id,
    get_page_definition,
    get_pages_adminsummary,
)
from .crud import (
    bulk_add_cards_to_pages,
    create_page,
    create_page_layout,
    delete_page,
    delete_writelock,
    get_page_layout,
    put_writelock,
    update_page,
    update_page_layout,
)
from .exceptions import (
    Page_CRUD_Error,
    Page_GET_Error,
    PageSharing_Error,
    SearchPageNotFoundError,
)

__all__ = [
    "PageAccess",
    "PageSharing_Error",
    "Page_CRUD_Error",
    "Page_GET_Error",
    "SearchPageNotFoundError",
    "add_page_owner",
    "bulk_add_cards_to_pages",
    "create_page",
    "create_page_layout",
    "delete_page",
    "delete_writelock",
    "get_page_access_list",
    "get_page_access_test",
    "get_page_by_id",
    "get_page_definition",
    "get_page_layout",
    "get_pages_adminsummary",
    "put_writelock",
    "update_page",
    "update_page_layout",
]
