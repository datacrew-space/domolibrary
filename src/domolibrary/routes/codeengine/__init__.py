"""
CodeEngine Package

This package provides codeengine management functionality split across multiple modules
for better organization.

Modules:
    exceptions: Exception classes for codeengine operations
    core: Core codeengine retrieval functions
    crud: Create, read, update, delete operations
    upload: Upload Python code to CodeEngine packages
"""

from . import core, crud, packages, upload

# Import all exception classes
# Import core functions
from .core import (
    CodeEngine_Package_Parts,
    delete_codeengine_package,
    delete_codeengine_package_version,
    execute_codeengine_function,
    get_codeengine_package_by_id,
    get_codeengine_package_by_id_and_version,
    get_current_package_version,
    get_package_versions,
    get_packages,
    test_package_is_identical,
    test_package_is_released,
    update_codeengine_package_owner,
)

# Import CRUD functions
from .crud import (
    CodeEnginePackageBuilder,
    create_codeengine_package,
    deploy_codeengine_package,
    increment_version,
    share_accounts_with_package,
    upsert_codeengine_package_version,
    upsert_package,
)
from .exceptions import (
    CodeEngine_CRUD_Error,
    CodeEngine_FunctionCallError,
    CodeEngine_GET_Error,
    CodeEngine_InvalidPackageError,
    SearchCodeEngineNotFoundError,
)
from .packages import generate_share_account_package

# Import upload functions
from .upload import upload_package_version

__all__ = [
    # CRUD functions
    "CodeEnginePackageBuilder",
    "CodeEngine_CRUD_Error",
    "CodeEngine_FunctionCallError",
    # Exception classes
    "CodeEngine_GET_Error",
    "CodeEngine_InvalidPackageError",
    "CodeEngine_Package_Parts",
    "SearchCodeEngineNotFoundError",
    "core",
    "create_codeengine_package",
    "crud",
    "delete_codeengine_package",
    "delete_codeengine_package_version",
    "deploy_codeengine_package",
    "execute_codeengine_function",
    "generate_share_account_package",
    "get_codeengine_package_by_id",
    "get_codeengine_package_by_id_and_version",
    "get_current_package_version",
    "get_package_versions",
    # Core functions
    "get_packages",
    "increment_version",
    "packages",
    "share_accounts_with_package",
    "test_package_is_identical",
    "test_package_is_released",
    "update_codeengine_package_owner",
    "upload",
    # Upload functions
    "upload_package_version",
    "upsert_codeengine_package_version",
    "upsert_package",
]
