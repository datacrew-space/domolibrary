"""Page classes and functionality.

This module provides comprehensive page management functionality for Domo pages,
organized using the subentity composition pattern:

- exceptions: Page-related exception classes
- core: Main DomoPage entity classes (DomoPage_Default, DomoPage factory)
- pages: DomoPages collection and hierarchy operations
- layout: Layout and content management subentity (DomoPageLayout)

Classes:
    DomoPage: Factory class for page operations
    DomoPage_Default: Default page implementation
    DomoPages: Collection class for managing multiple pages
    DomoPageAccessController: Access control subentity
    DomoPageLayout: Layout and content management subentity

Example:
    Basic page usage with subentities:

        >>> page = await DomoPage.get_by_id(page_id="123", auth=auth)
        >>> access_list = await page.Access.get_accesslist()
        >>> owners = await page.Access.get_owners()

        >>> # Get cards
        >>> cards = await page.Layout.get_cards()
        >>> # Update layout
        >>> await page.Layout.update(body={...})
"""

__all__ = [
    "DomoLineageLink_Page",
    "DomoLineage_Page",
    "DomoPage",
    "DomoPageAccessController",
    "DomoPageLayout",
    "DomoPage_Default",
    "DomoPage_GetRecursive",
    "DomoPages",
    "Page_NoAccess",
]

# Import core classes
from .access_controller import DomoPageAccessController
from .core import DomoPage, DomoPage_Default

# Import exceptions
from .exceptions import DomoPage_GetRecursive, Page_NoAccess
from .layout import DomoPageLayout
from .lineage import DomoLineage_Page, DomoLineageLink_Page
from .pages import DomoPages
