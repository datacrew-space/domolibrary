"""
Objectives (Goals) Package

This package provides objective/goal management functionality for Domo's Goals
product, split across multiple modules for better organization.

Modules:
    exceptions: Exception classes for objective operations
    core: Core objective retrieval functions (search, profile, periods, events, reports)
    crud: Create, read, update, delete operations for objectives
    key_results: Read, create, update, delete operations for key results
    tags: Create, read, update, delete operations for tags and tag categories
"""

from .core import (
    get_events,
    get_objective_drafts,
    get_objectives,
    get_objectives_needing_update,
    get_objectives_report,
    get_periods,
    get_personal_objectives,
    get_team_objectives,
)
from .crud import (
    create_objective,
    delete_objective,
    generate_create_objective_body,
    update_objective,
)
from .exceptions import (
    Category_CRUD_Error,
    KeyResult_CRUD_Error,
    KeyResult_GET_Error,
    Objectives_CreateParams_Error,
    Objectives_CRUD_Error,
    Objectives_GET_Error,
    Tag_CRUD_Error,
)
from .key_results import (
    create_key_result,
    delete_key_result,
    generate_create_key_result_body,
    get_key_result_chart,
    get_key_result_values,
    update_key_result,
    update_key_result_tags,
)
from .tags import (
    create_category,
    create_tag,
    delete_category,
    delete_tag,
    generate_create_category_body,
    generate_create_tag_body,
    get_tag_categories,
    get_tags,
    update_category,
    update_tag,
)

__all__ = [
    "Category_CRUD_Error",
    "KeyResult_CRUD_Error",
    "KeyResult_GET_Error",
    "Objectives_CRUD_Error",
    "Objectives_CreateParams_Error",
    # Exception classes
    "Objectives_GET_Error",
    "Tag_CRUD_Error",
    "create_category",
    "create_key_result",
    "create_objective",
    "create_tag",
    "delete_category",
    "delete_key_result",
    "delete_objective",
    "delete_tag",
    "generate_create_category_body",
    "generate_create_key_result_body",
    # CRUD functions - objectives
    "generate_create_objective_body",
    "generate_create_tag_body",
    "get_events",
    # Key result functions
    "get_key_result_chart",
    "get_key_result_values",
    "get_objective_drafts",
    # Core functions
    "get_objectives",
    "get_objectives_needing_update",
    "get_objectives_report",
    "get_periods",
    "get_personal_objectives",
    "get_tag_categories",
    # Tag and category functions
    "get_tags",
    "get_team_objectives",
    "update_category",
    "update_key_result",
    "update_key_result_tags",
    "update_objective",
    "update_tag",
]
