# Enum vs Register Pattern - Quick Reference Guide

> Last updated: 2025-01-XX
> See also: [Register Pattern Design Guide](./register-pattern.md)

## Quick Decision Tree

```
Do you need to add new types without modifying core code?
│
├─ NO → Use Enum
│   └─ Is it a fixed set of API values?
│       ├─ YES → Use Enum ✅
│       └─ NO → Still use Enum (simple value mapping)
│
└─ YES → Use Register Pattern
    └─ Does each type need unique behavior/implementation?
        ├─ YES → Use Register Pattern ✅
        └─ NO → Still use Enum (extensibility not needed)
```

## When to Use Enum

**Use `DomoEnumMixin` + `Enum` when:**

1. ✅ **Fixed, known set of values** - The complete list is defined at design time
2. ✅ **API contract enforcement** - The enum represents official API values
3. ✅ **Simple value mapping** - Direct string/value correspondence
4. ✅ **Type safety** - You need compile-time validation
5. ✅ **No type-specific behavior** - All values are treated the same way

### Examples from Routes Codebase

#### ✅ Good Enum Usage: `Collection_Permission_Enum`

```python
# routes/appdb/collections.py
class Collection_Permission_Enum(DomoEnumMixin, Enum):
    READ_CONTENT = "READ_CONTENT"
    ADMIN = "ADMIN"
    UPDATE_CONTENT = "UPDATE_CONTENT"
```

**Why Enum is correct:**
- Fixed set of 3 permission values defined by API
- No extensibility needed (API won't add new permissions)
- Simple string mapping
- No type-specific behavior

#### ✅ Good Enum Usage: `GroupType_Enum`

```python
# routes/group.py
class GroupType_Enum(DomoEnumMixin, Enum):
    OPEN = "open"
    ADHOC = "adHoc"
    CLOSED = "closed"
    DIRECTORY = "directory"
    DYNAMIC = "dynamic"
    SYSYTEM = "system"
```

**Why Enum is correct:**
- Fixed set of group types defined by Domo API
- Stable API contract
- Simple value mapping
- All types handled the same way

#### ✅ Good Enum Usage: `UserProperty_Type`

```python
# routes/user/properties.py
class UserProperty_Type(DomoEnumMixin, Enum):
    display_name = "displayName"
    email_address = "emailAddress"
    phone_number = "phoneNumber"
    title = "title"
    # ... 12 total property types
```

**Why Enum is correct:**
- Fixed set of user property types
- Represents stable API field names
- Simple mapping (snake_case → camelCase)
- No type-specific behavior needed

#### ✅ Good Enum Usage: `ApiClient_ScopeEnum`

```python
# routes/instance_config/api_client.py
class ApiClient_ScopeEnum(DomoEnumMixin, Enum):
    DATA = "data"
    WORKFLOW = "workflow"
    AUDIT = "audit"
    BUZZ = "buzz"
    USER = "user"
    ACCOUNT = "account"
    DASHBOARD = "dashboard"
```

**Why Enum is correct:**
- Fixed set of API scopes
- Defined by Domo API contract
- Simple string values
- All scopes treated identically

## When to Use Register Pattern

**Use the register pattern when:**

1. ✅ **Extensibility required** - New types can be added without modifying core code
2. ✅ **Type-specific behavior** - Each registered type has its own implementation class
3. ✅ **Plugin architecture** - Third parties or future modules need to add types
4. ✅ **Dynamic discovery** - You need to look up and instantiate types at runtime
5. ✅ **Open/Closed Principle** - Code should be open for extension, closed for modification

### Examples from Codebase

#### ✅ Good Register Pattern Usage: `StreamConfig_Mapping`

```python
# classes/DomoDataset/stream_configs/_base.py
_MAPPING_REGISTRY: dict[str, type[StreamConfig_Mapping]] = {}

@register_mapping("snowflake")
@dataclass
class SnowflakeMapping(StreamConfig_Mapping):
    sql: str = "query"
    warehouse: str = "warehouseName"
    database_name: str = "databaseName"
```

**Why Register Pattern is correct:**
- New data provider types added frequently
- Each provider has unique field mappings
- Extensible without modifying core code
- Type-specific behavior (different field names per provider)

#### ✅ Good Register Pattern Usage: `DomoAccount_Config`

```python
# classes/DomoAccount/config.py
_ACCOUNT_CONFIG_REGISTRY: dict[str, type[DomoAccount_Config]] = {}

@register_account_config("snowflake")
@dataclass
class DomoAccount_Config_Snowflake(DomoAccount_Config):
    account: str = None
    username: str = None
    password: str = field(repr=False, default=None)
    role: str = None
```

**Why Register Pattern is correct:**
- 50+ connector types (and growing)
- Each connector has unique configuration fields
- New connectors added without touching core code
- Type-specific serialization logic

## Edge Cases & Ambiguous Examples

### ⚠️ Consider Register Pattern: `Datacenter_Enum`

```python
# routes/datacenter/core.py
class Datacenter_Enum(DomoEnumMixin, Enum):
    ACCOUNT = "ACCOUNT"
    CARD = "CARD"
    DATAFLOW = "DATAFLOW"
    DATASET = "DATASET"
    GROUP = "GROUP"
    PAGE = "PAGE"
    USER = "USER"
    CONNECTOR = "CONNECTOR"
    PACKAGE = "PACKAGE"
    DATA_APP = "DATA_APP"
```

**Analysis:**
- Currently used for type identification only
- All entity types handled the same way
- **Keep as Enum** if just used for filtering/searching
- **Convert to Register Pattern** if you need:
  - Entity-specific search implementations
  - Different lineage behavior per type
  - Type-specific sharing logic

**Current Decision:** ✅ Keep as Enum (just type identification)

### ✅ Valid Pattern: Enum with Functions (Python 3.11+)

```python
# routes/jupyter/content.py
from enum import Enum, member
from functools import partial

class GenerateUpdateJupyterBody_Enum(DomoEnumMixin, Enum):
    """Enum mapping content types to body generation functions.

    Uses Python 3.11's member() to store callable functions as enum values.
    This is a valid pattern for fixed function registries.
    """
    IPYNB = member(partial(generate_update_jupyter_body__ipynb))
    DIRECTORY = member(partial(generate_update_jupyter_body__directory))
    TEXT = member(partial(generate_update_jupyter_body__text))
    default = member(partial(generate_update_jupyter_body__text))

# Usage
body_gen = GenerateUpdateJupyterBody_Enum.get("ipynb")
result = body_gen.value(body=body, content_path=path)
```

**Why this is valid:**
- ✅ Fixed set of 3 content types (no extensibility needed)
- ✅ Uses Python 3.11+ `member()` for non-hashable values (functions)
- ✅ Provides type-safe lookup with enum benefits
- ✅ Clear naming (`_Enum` suffix indicates enum pattern)
- ✅ Simpler than register pattern for fixed set

**When to use this pattern:**
- Fixed set of functions (not extensible)
- Need enum-like lookup and type safety
- Python 3.11+ available
- Functions are simple (no complex state)

**Alternative (if extensibility needed):**
```python
# Use register pattern if new content types will be added
@register_jupyter_body_generator("text")
def generate_text_body(new_content, content_path):
    ...
```

## Decision Matrix

| Criteria | Use Enum | Use Register Pattern |
|----------|----------|---------------------|
| **Fixed set of values** | ✅ Yes | ❌ No |
| **API contract values** | ✅ Yes | ❌ No |
| **Extensibility needed** | ❌ No | ✅ Yes |
| **Type-specific behavior** | ❌ No | ✅ Yes |
| **Plugin architecture** | ❌ No | ✅ Yes |
| **Simple value mapping** | ✅ Yes | ❌ No |
| **Runtime discovery** | ❌ No | ✅ Yes |
| **Compile-time safety** | ✅ Yes | ⚠️ Partial |

## Common Patterns in Routes

### Pattern 1: API Value Enums (Always Use Enum)

```python
# Permission levels, status codes, API constants
class Permission_Enum(DomoEnumMixin, Enum):
    READ = "READ"
    WRITE = "WRITE"
    ADMIN = "ADMIN"
```

**Rule:** If the API defines it, use Enum.

### Pattern 2: Optional Parts Enums (Always Use Enum)

```python
# routes/card.py
class Card_OptionalParts_Enum(DomoEnumMixin, Enum):
    DATASOURCES = "datasources"
    PROPERTIES = "properties"
```

**Rule:** If it's a list of API query parameters, use Enum.

### Pattern 3: Entity Type Enums (Consider Context)

```python
# If just for identification:
class EntityType_Enum(DomoEnumMixin, Enum):  # ✅ Enum
    DATASET = "DATASET"
    CARD = "CARD"

# If each type needs different behavior:
@register_entity_handler("dataset")
class DatasetHandler:  # ✅ Register Pattern
    def process(self): ...
```

**Rule:** Enum for identification, Register Pattern for behavior.

## Migration Checklist

When evaluating if an enum should become a register pattern:

- [ ] Will new types be added frequently?
- [ ] Does each type need unique implementation?
- [ ] Can types be added without modifying core code?
- [ ] Is there type-specific behavior beyond value mapping?
- [ ] Do you need runtime type discovery?

**If 3+ answers are YES → Consider Register Pattern**

## Best Practices

### 1. Document Your Choice

```python
class Collection_Permission_Enum(DomoEnumMixin, Enum):
    """API-defined permission levels for collections.

    These are the only 3 permission values accepted by the Domo API.
    Use Enum (not register pattern) because:
    - Fixed set defined by API contract
    - No extensibility needed
    - Simple value mapping
    """
    READ_CONTENT = "READ_CONTENT"
    ADMIN = "ADMIN"
    UPDATE_CONTENT = "UPDATE_CONTENT"
```

### 2. Use Consistent Naming

```python
# ✅ Good: Clear it's an enum
class GroupType_Enum(DomoEnumMixin, Enum):
    ...

# ✅ Good: Clear naming (already renamed)
class GenerateUpdateJupyterBody_Enum(DomoEnumMixin, Enum):
    # Uses member() to store functions - valid pattern for fixed function registry
```

### 3. Normalize Enum Values

```python
# ✅ Use normalize_enum() utility
from ...utils import enums as dmue

group_type = dmue.normalize_enum(group_type)  # Handles Enum | str
```

## Summary

**Use Enum when:**
- Fixed set of API values
- Simple value mapping
- No extensibility needed
- Type safety is valuable

**Use Register Pattern when:**
- Extensibility required
- Type-specific behavior
- Plugin architecture
- Dynamic discovery needed

**Current Routes Codebase:**
- ✅ All route enums are correctly using Enum pattern
- ✅ No route enums need conversion to Register Pattern
- ✅ `GenerateUpdateJupyterBody_Enum` correctly named and uses valid enum-with-functions pattern

## References

- [Register Pattern Design Guide](./register-pattern.md) - Full implementation details
- [Dynamic Property Registration](./dynamic-property-registration.md) - Related pattern
- [Subentity Pattern](./subentity-pattern.md) - Related architectural guidance
