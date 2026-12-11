"""
Account Package

This package provides account management functionality split across multiple modules for better organization.

Modules:
    exceptions: Exception classes for account operations
    core: Core account retrieval functions
    oauth: OAuth-specific account functions
    config: Account configuration management
    crud: Create, read, update, delete operations
    sharing: Account sharing and access management
"""

# Import all exception classes
# Import configuration functions
# Import sharing functions and classes
from .access import (
    Access,
    AccountAccess,
    AccountAccess_v1,
    generate_share_account_payload,
    generate_share_account_v1_payload,
    generate_share_account_v2_payload,
    get_account_accesslist,
    get_oauth_account_accesslist,
    share_account,
    share_account_v1,
    share_oauth_account,
)
from .config import (
    get_account_config,
    get_oauth_account_config,
    update_account_config,
    update_oauth_account_config,
)

# Import core functions
from .core import get_account_by_id, get_accounts, get_available_data_providers

# Import CRUD functions
from .crud import (
    create_account,
    create_oauth_account,
    delete_account,
    delete_oauth_account,
    generate_create_account_body,
    generate_create_oauth_account_body,
    update_account_name,
    update_oauth_account_name,
)
from .exceptions import (
    Account_Config_Error,
    Account_CreateParams_Error,
    Account_CRUD_Error,
    Account_GET_Error,
    AccountNoMatchError,
    AccountSharing_Error,
    SearchAccountNotFoundError,
)

# Import OAuth functions
from .oauth import get_oauth_account_by_id, get_oauth_accounts

__all__ = [
    # Sharing functions and classes
    "Access",
    "AccountAccess",
    "AccountAccess_v1",
    "AccountNoMatchError",
    "AccountSharing_Error",
    "Account_CRUD_Error",
    "Account_Config_Error",
    "Account_CreateParams_Error",
    # Exception classes
    "Account_GET_Error",
    "SearchAccountNotFoundError",
    "create_account",
    "create_oauth_account",
    "delete_account",
    "delete_oauth_account",
    # CRUD functions
    "generate_create_account_body",
    "generate_create_oauth_account_body",
    "generate_share_account_payload",
    "generate_share_account_v1_payload",
    "generate_share_account_v2_payload",
    "get_account_accesslist",
    "get_account_by_id",
    # Configuration functions
    "get_account_config",
    "get_accounts",
    # Core functions
    "get_available_data_providers",
    "get_oauth_account_accesslist",
    "get_oauth_account_by_id",
    "get_oauth_account_config",
    # OAuth functions
    "get_oauth_accounts",
    "share_account",
    "share_account_v1",
    "share_oauth_account",
    "update_account_config",
    "update_account_name",
    "update_oauth_account_config",
    "update_oauth_account_name",
]
