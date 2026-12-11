"""
Authentication Provider System
=============================

This module provides a flexible, extensible authentication system with multiple provider strategies.

**Key Components:**
- `AuthMethod`: Enum of authentication strategies
- `AuthResult`: Dataclass tracking which method succeeded and metadata
- `AuthProvider`: Protocol for implementing custom providers
- Built-in providers: Environment, CodeEngine, OnePassword
- `get_auth_with_providers`: Main orchestration function

**Usage:**

Basic usage with default providers:
```python
from domolibrary.integrations.auth import get_auth_with_providers

# Try all available methods in order
result = await get_auth_with_providers(
    target_instance="my-instance",
    vault_id="op-vault-id"  # Optional: enables OnePassword
)

print(f"Authenticated via {result.method.value}")
auth = result.auth  # Use the DomoAuth instance
```

Custom provider chain:
```python
from domolibrary.integrations.auth import (
    get_auth_with_providers,
    EnvironmentAuthProvider,
    OnePasswordAuthProvider
)

providers = [
    OnePasswordAuthProvider(),
    EnvironmentAuthProvider(),
]

result = await get_auth_with_providers(
    providers=providers,
    target_instance="my-instance",
    vault_id="op-vault-id"
)
```

Custom provider implementation:
```python
from domolibrary.integrations.auth import AuthProvider, AuthMethod
import domolibrary.auth as dmda
from domolibrary.base.exceptions import DomoError
from domolibrary.utils.logging import get_colored_logger

logger = get_colored_logger()

class VaultAuthProvider:
    def __init__(self):
        self.method = AuthMethod.CUSTOM

    async def try_auth(self, **kwargs) -> dmda.DomoAuth | None:
        # Your custom authentication logic
        try:
            token = retrieve_from_vault(kwargs.get('vault_key'))
            return dmda.DomoTokenAuth(
                domo_instance=kwargs['target_instance'],
                domo_access_token=token
            )
        except DomoError as e:
            await logger.warning(f"vault auth not available: {e}")
            return None
```

**OnePassword Utilities:**

Direct access to OnePassword utilities:
```python
from domolibrary.integrations.auth.onepassword import (
    generate_client,
    get_item_by_title,
    get_auth_from_onepass
)

# Create a 1Password client
client = await generate_client()

# Get an item by title
item = await get_item_by_title(client, vault_id="...", title="sdk_instance")

# Get auth directly (without provider system)
auth = await get_auth_from_onepass(
    vault_id="...",
    item_title="sdk_instance"
)
```
"""

from .core import AuthMethod, AuthProvider, AuthResult, get_auth_with_providers
from .providers import (
    CodeEngineAuthProvider,
    EnvironmentAuthProvider,
    OnePasswordAuthProvider,
)

# OnePassword utilities are available but not exported by default
# Users can import them explicitly: from domolibrary.integrations.auth.onepassword import ...

__all__ = [
    "AuthMethod",
    "AuthProvider",
    "AuthResult",
    "CodeEngineAuthProvider",
    "EnvironmentAuthProvider",
    "OnePasswordAuthProvider",
    "get_auth_with_providers",
]
