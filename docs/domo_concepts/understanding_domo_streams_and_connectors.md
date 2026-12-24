# Understanding Domo Streams and Connectors

> **Last Updated:** 2026-05-11
> **Status:** ✅ Complete

## Table of Contents

1. [Overview](#overview)
2. [Core Concepts](#core-concepts)
3. [Working with Streams](#working-with-streams)
4. [Stream Configuration](#stream-configuration)
5. [Common Connector Types](#common-connector-types)
6. [Code Examples](#code-examples)
7. [API Reference](#api-reference)
8. [Best Practices](#best-practices)
9. [Troubleshooting](#troubleshooting)

---

## Overview

**Domo Streams** represent data connectors that bring external data into Domo. Each stream defines how to connect to a data source (like Snowflake, AWS Athena, or Google Sheets) and what data to retrieve.

### Key Concepts

| Concept | Description |
|---------|-------------|
| **Stream** | A configured connection to a data source |
| **Connector** | The type of data source (Snowflake, Athena, etc.) |
| **Configuration** | Connection parameters (credentials, queries, etc.) |
| **Dataset** | The Domo dataset that receives the streamed data |

### Why Streams Matter

Streams are the primary way data enters Domo from external sources:

```mermaid
graph LR
    A[External Data Source] -->|Stream| B[Domo Dataset]
    B -->|Powers| C[Cards & Dashboards]

    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#e1ffe1
```

---

## Core Concepts

### Stream Lifecycle

```mermaid
sequenceDiagram
    participant User
    participant Stream
    participant DataSource
    participant Dataset

    User->>Stream: Configure connection
    Stream->>DataSource: Test connection
    DataSource-->>Stream: Success
    User->>Stream: Run stream
    Stream->>DataSource: Fetch data
    DataSource-->>Stream: Return data
    Stream->>Dataset: Load data
    Dataset-->>User: Data available
```

### Stream Components

Every stream has three main components:

1. **Transport** - How to connect (credentials, host, port)
2. **Query/Selection** - What data to retrieve (SQL, file path, etc.)
3. **Schedule** - When to run (hourly, daily, on-demand)

### Connector Types

Domo supports 100+ connector types, grouped into categories:

| Category | Examples | Use Case |
|----------|----------|----------|
| **Database** | Snowflake, PostgreSQL, MySQL | SQL databases |
| **Cloud Storage** | AWS S3, Google Cloud Storage | File-based data |
| **Analytics** | Adobe Analytics, Google Analytics | Web/app analytics |
| **Spreadsheets** | Google Sheets, Excel Online | Collaborative docs |
| **APIs** | REST, GraphQL | Custom integrations |

---

## Working with Streams

### Retrieving a Stream

```python
from domolibrary.auth.token import DomoTokenAuth
from domolibrary.classes.DomoDataset.stream import DomoStream

# Authenticate
auth = DomoTokenAuth(
    domo_instance="my-instance",
    domo_access_token="my-token"
)

# Get stream by ID
stream = await DomoStream.get_by_id(
    auth=auth,
    stream_id="abc123"
)

print(f"Stream: {stream.id}")
print(f"Connector: {stream.data_provider_key}")
print(f"Dataset: {stream.parent.id}")
```

### Stream Properties

All streams have these core properties:

```python
# Identity
stream.id                    # Stream ID
stream.data_provider_key     # Connector type (e.g., "snowflake")
stream.transport_description # Human-readable connector name

# Relationship
stream.parent               # Associated DomoDataset
stream.parent_id            # Dataset ID

# Configuration
stream.configuration        # Raw configuration dict
stream.typed_config         # Typed configuration object

# Schedule
stream.update_method        # "REPLACE", "APPEND", etc.
```

### Listing Dataset Streams

```python
from domolibrary.classes.DomoDataset.core import DomoDataset

# Get dataset
dataset = await DomoDataset.get_by_id(
    auth=auth,
    dataset_id="dataset-id"
)

# Get all streams for this dataset
await dataset.Streams.get()

for stream in dataset.Streams.streams:
    print(f"{stream.id}: {stream.data_provider_key}")
```

---

## Stream Configuration

### Accessing Configuration

Streams store configuration in two formats:

1. **Raw configuration** (`stream.configuration`) - Original API response
2. **Typed configuration** (`stream.typed_config`) - Parsed into typed object

```python
# Get stream
stream = await DomoStream.get_by_id(auth=auth, stream_id="abc123")

# Access typed configuration
config = stream.typed_config

# Configuration varies by connector type
if stream.data_provider_key == "snowflake":
    print(f"Warehouse: {config.warehouse}")
    print(f"Database: {config.database}")
    print(f"Query: {config.query}")
```

### Unified Property Access

Different connectors use different parameter names for similar concepts. domolibrary provides **unified properties** that work across connector types:

```python
# Unified access works regardless of connector
stream = await DomoStream.get_by_id(auth=auth, stream_id="abc123")

# SQL query (works for Snowflake, Athena, PostgreSQL, etc.)
sql = stream.sql

# Database name (works across DB connectors)
database = stream.database

# Warehouse (Snowflake-specific)
warehouse = stream.warehouse
```

**Available unified properties:**

| Property | Description | Example Connectors |
|----------|-------------|-------------------|
| `sql` | SQL query or selection statement | Snowflake, Athena, PostgreSQL |
| `database` | Database name | Snowflake, PostgreSQL, MySQL |
| `warehouse` | Compute resource | Snowflake variants |
| `schema` | Database schema | Snowflake, PostgreSQL |
| `table` | Table name | Athena, various |
| `bucket` | Cloud storage bucket | AWS S3 |
| `spreadsheet` | Spreadsheet ID | Google Sheets |
| `report_id` | Report/survey ID | Adobe Analytics, Qualtrics |
| `host` | Server address | PostgreSQL, SharePoint |
| `port` | Port number | PostgreSQL |
| `file_url` | File URL | Various file connectors |

### Example: Cross-Connector Query Access

```python
async def get_stream_query(stream_id: str):
    """Get SQL query regardless of connector type."""
    stream = await DomoStream.get_by_id(auth=auth, stream_id=stream_id)

    # Works for Snowflake, Athena, PostgreSQL, etc.
    if stream.sql:
        return stream.sql
    else:
        return "Non-SQL connector"

# Usage
snowflake_query = await get_stream_query("snowflake-stream-id")
athena_query = await get_stream_query("athena-stream-id")
postgres_query = await get_stream_query("postgres-stream-id")
```

---

## Common Connector Types

### Database Connectors

#### Snowflake

```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="snowflake-id")

# Snowflake-specific properties
print(f"SQL: {stream.sql}")
print(f"Database: {stream.database}")
print(f"Warehouse: {stream.warehouse}")
print(f"Schema: {stream.schema}")

# Check connector type
assert stream.data_provider_key == "snowflake"
```

#### AWS Athena

```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="athena-id")

# Athena-specific properties
print(f"SQL: {stream.sql}")
print(f"Database: {stream.database}")
print(f"Table: {stream.table}")

assert stream.data_provider_key == "aws-athena"
```

#### PostgreSQL

```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="postgres-id")

# PostgreSQL-specific properties
print(f"SQL: {stream.sql}")
print(f"Database: {stream.database}")
print(f"Schema: {stream.schema}")
print(f"Host: {stream.host}")
print(f"Port: {stream.port}")

assert stream.data_provider_key == "postgresql"
```

### Cloud Storage Connectors

#### Amazon S3

```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="s3-id")

# S3-specific properties
print(f"Bucket: {stream.bucket}")
print(f"File URL: {stream.file_url}")

assert stream.data_provider_key.startswith("amazon-s3")
```

### Spreadsheet Connectors

#### Google Sheets

```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="sheets-id")

# Google Sheets-specific properties
print(f"Spreadsheet: {stream.spreadsheet}")

assert "google" in stream.data_provider_key.lower()
```

### Analytics Connectors

#### Adobe Analytics

```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="adobe-id")

# Adobe-specific properties
print(f"Report Suite: {stream.report_id}")

assert stream.data_provider_key == "adobe-analytics"
```

---

## Code Examples

### Example 1: List All Streams by Connector Type

```python
async def categorize_streams(dataset_id: str):
    """Group dataset streams by connector type."""
    dataset = await DomoDataset.get_by_id(auth=auth, dataset_id=dataset_id)
    await dataset.Streams.get()

    by_type = {}
    for stream in dataset.Streams.streams:
        connector = stream.data_provider_key
        if connector not in by_type:
            by_type[connector] = []
        by_type[connector].append(stream.id)

    print("Streams by connector type:")
    for connector, stream_ids in by_type.items():
        print(f"  {connector}: {len(stream_ids)} streams")

    return by_type
```

### Example 2: Extract SQL Queries from All Streams

```python
async def extract_all_queries(dataset_id: str):
    """Extract SQL queries from all SQL-based streams."""
    dataset = await DomoDataset.get_by_id(auth=auth, dataset_id=dataset_id)
    await dataset.Streams.get()

    queries = {}
    for stream in dataset.Streams.streams:
        if stream.sql:  # Has SQL query
            queries[stream.id] = {
                "connector": stream.data_provider_key,
                "database": stream.database,
                "query": stream.sql
            }

    return queries

# Usage
queries = await extract_all_queries("dataset-id")
for stream_id, info in queries.items():
    print(f"\nStream: {stream_id}")
    print(f"Connector: {info['connector']}")
    print(f"Database: {info['database']}")
    print(f"Query preview: {info['query'][:100]}...")
```

### Example 3: Validate Stream Configuration

```python
async def validate_stream_config(stream_id: str):
    """Validate that stream has required configuration."""
    stream = await DomoStream.get_by_id(auth=auth, stream_id=stream_id)

    issues = []

    # Check SQL-based connectors
    if stream.data_provider_key in ["snowflake", "aws-athena", "postgresql"]:
        if not stream.sql:
            issues.append("Missing SQL query")
        if not stream.database:
            issues.append("Missing database name")

    # Check cloud storage connectors
    if "s3" in stream.data_provider_key:
        if not stream.bucket:
            issues.append("Missing S3 bucket")

    # Check spreadsheet connectors
    if "google-sheets" in stream.data_provider_key:
        if not stream.spreadsheet:
            issues.append("Missing spreadsheet ID")

    if issues:
        print(f"❌ Stream {stream_id} has issues:")
        for issue in issues:
            print(f"   - {issue}")
        return False
    else:
        print(f"✅ Stream {stream_id} configuration valid")
        return True
```

### Example 4: Find Streams Using Specific Database

```python
async def find_streams_by_database(database_name: str):
    """Find all streams connecting to a specific database."""
    # This would require iterating through datasets or having a stream inventory
    # Simplified example for a single dataset:

    dataset = await DomoDataset.get_by_id(auth=auth, dataset_id="dataset-id")
    await dataset.Streams.get()

    matching_streams = []
    for stream in dataset.Streams.streams:
        if stream.database and stream.database.lower() == database_name.lower():
            matching_streams.append({
                "stream_id": stream.id,
                "connector": stream.data_provider_key,
                "query": stream.sql[:100] if stream.sql else None
            })

    return matching_streams

# Usage
prod_streams = await find_streams_by_database("PRODUCTION_DB")
print(f"Found {len(prod_streams)} streams using PRODUCTION_DB")
```

### Example 5: Compare Stream Configurations

```python
async def compare_streams(stream_id1: str, stream_id2: str):
    """Compare configuration between two streams."""
    stream1 = await DomoStream.get_by_id(auth=auth, stream_id=stream_id1)
    stream2 = await DomoStream.get_by_id(auth=auth, stream_id=stream_id2)

    print("Stream Comparison:")
    print(f"\nStream 1: {stream_id1}")
    print(f"  Connector: {stream1.data_provider_key}")
    print(f"  Database: {stream1.database}")
    print(f"  SQL: {stream1.sql[:50] if stream1.sql else 'N/A'}...")

    print(f"\nStream 2: {stream_id2}")
    print(f"  Connector: {stream2.data_provider_key}")
    print(f"  Database: {stream2.database}")
    print(f"  SQL: {stream2.sql[:50] if stream2.sql else 'N/A'}...")

    # Highlight differences
    if stream1.data_provider_key != stream2.data_provider_key:
        print("\n⚠️  Different connector types")

    if stream1.database != stream2.database:
        print("\n⚠️  Different databases")

    if stream1.sql != stream2.sql:
        print("\n⚠️  Different SQL queries")
```

---

## API Reference

### DomoStream Class

```python
@dataclass
class DomoStream(DomoEntity):
    """Represents a Domo data connector stream."""

    # Core attributes
    id: str
    auth: DomoAuth
    parent: DomoDataset  # Parent dataset
    parent_id: str

    # Connector info
    data_provider_key: str  # Connector type
    transport_description: str  # Human-readable name

    # Configuration
    configuration: dict  # Raw configuration
    typed_config: Any  # Typed configuration object

    # Schedule
    update_method: str  # "REPLACE", "APPEND", etc.
```

#### Class Methods

```python
@classmethod
async def get_by_id(
    cls,
    auth: DomoAuth,
    stream_id: str,
    **kwargs
) -> "DomoStream":
    """Retrieve stream by ID.

    Args:
        auth: Authentication object
        stream_id: Stream identifier

    Returns:
        DomoStream instance
    """
```

#### Instance Methods

```python
async def swap_connector(
    self,
    data_provider_key: str,
    transport_description: str,
    configuration: list[dict] | None = None,
    account_id: str | None = None,
    **kwargs,
) -> "DomoStream":
    """Swap the stream's connector type.

    Calls generate_update_body(), executes the PUT via update(),
    and refreshes the stream object from the API response.

    Args:
        data_provider_key: New connector type (e.g. "domostats")
        transport_description: Java class path (e.g. "com.domo.connector.domostats")
        configuration: New connector configuration items
        account_id: Account ID for connectors requiring auth

    Returns:
        Updated DomoStream (self)
    """

def generate_update_body(
    self,
    data_provider_key: str | None = None,
    transport_description: str | None = None,
    configuration: list[dict] | None = None,
    account_id: str | None = None,
    dataset_name: str | None = None,
    dataset_description: str | None = None,
    **kwargs,
) -> dict:
    """Generate a PUT body for stream update from current state + overrides.

    Composes a valid body for PUT /api/data/v1/streams/{id} using the
    stream's current state, with optional overrides. Filters internal
    config keys (retry.retryNumber, updatemode.mode, _description_)
    that cause 500 errors on the API.

    Args:
        data_provider_key: Override connector type
        transport_description: Override transport description
        configuration: Override configuration items
        account_id: Override account ID
        dataset_name: Override dataset name
        dataset_description: Override dataset description

    Returns:
        dict suitable for PUT /api/data/v1/streams/{id}
    """
```

#### Properties

```python
# Unified properties (work across connectors)
@property
def sql(self) -> str | None:
    """SQL query or selection statement."""

@property
def database(self) -> str | None:
    """Database name."""

@property
def warehouse(self) -> str | None:
    """Compute warehouse (Snowflake)."""

@property
def schema(self) -> str | None:
    """Database schema."""

@property
def table(self) -> str | None:
    """Table name."""

@property
def bucket(self) -> str | None:
    """Cloud storage bucket."""

@property
def spreadsheet(self) -> str | None:
    """Spreadsheet ID."""

@property
def report_id(self) -> str | None:
    """Report or survey ID."""

@property
def host(self) -> str | None:
    """Server host address."""

@property
def port(self) -> str | None:
    """Server port."""

@property
def file_url(self) -> str | None:
    """File URL."""
```

### DomoStreams Manager

```python
@dataclass
class DomoStreams(DomoManager):
    """Manager for dataset streams collection."""

    auth: DomoAuth
    parent: DomoDataset
    streams: list[DomoStream] = field(default_factory=list)

    async def get(self, **kwargs) -> list[DomoStream]:
        """Retrieve all streams for parent dataset."""
```

### DomoDataset.duplicate (Instance Method)

```python
async def duplicate(
    self,
    new_name: str,
    override_data_provider_key: str | None = None,
    override_transport_description: str | None = None,
    override_configuration: list[dict] | None = None,
    is_execute: bool = False,
    **kwargs,
) -> "DomoDataset":
    """Create a copy of this dataset with its stream configuration.

    Creates a new dataset + stream via POST /api/data/v1/streams using
    the same connector config as the source. Optionally overrides the
    connector type at creation time. Auto-hydrates the source stream
    before duplication and filters internal config keys.

    Args:
        new_name: Name for the new dataset
        override_data_provider_key: Override connector type
        override_transport_description: Override transport description
        override_configuration: Override configuration items
        is_execute: Whether to run the stream immediately after creation

    Returns:
        New DomoDataset instance
    """
```

---

## Best Practices

### 1. **Use Unified Properties**

Access configuration through unified properties instead of raw config:

```python
# ✅ Good - works across connectors
sql_query = stream.sql
db_name = stream.database

# ❌ Avoid - connector-specific
if stream.data_provider_key == "snowflake":
    sql_query = stream.typed_config.query
elif stream.data_provider_key == "aws-athena":
    sql_query = stream.typed_config.enteredCustomQuery
```

### 2. **Check for None Values**

Unified properties return `None` if not applicable:

```python
# ✅ Good - handle None
if stream.sql:
    print(f"Query: {stream.sql}")
else:
    print("Non-SQL connector")

# ❌ Bad - assumes property exists
print(f"Query: {stream.sql}")  # May print "Query: None"
```

### 3. **Use Type Checking for Connector-Specific Logic**

```python
# ✅ Good - explicit type checking
if stream.data_provider_key == "snowflake":
    # Snowflake-specific logic
    warehouse = stream.warehouse
elif stream.data_provider_key == "aws-athena":
    # Athena-specific logic
    table = stream.table
```

### 4. **Cache Stream Retrieval**

Avoid repeated API calls for the same stream:

```python
# ✅ Good - cache streams
dataset = await DomoDataset.get_by_id(auth=auth, dataset_id="id")
await dataset.Streams.get()  # Fetch once

for stream in dataset.Streams.streams:
    # Use cached streams
    process_stream(stream)

# ❌ Bad - repeated fetches
for stream_id in stream_ids:
    stream = await DomoStream.get_by_id(auth=auth, stream_id=stream_id)
    process_stream(stream)
```

### 5. **Handle Multiple Connector Variants**

Some connectors have multiple variants with similar names:

```python
# ✅ Good - flexible matching
is_snowflake = "snowflake" in stream.data_provider_key.lower()
# Matches: "snowflake", "snowflakekeypairauthentication", etc.

is_s3 = stream.data_provider_key.startswith("amazon-s3")
# Matches: "amazon-s3-advanced", "amazon-s3-advanced-hpa", etc.
```

---

## Connector Swap & Dataset Duplication

### Changing a Dataset's Connector Type

You can change a dataset's connector type by updating its stream's `dataProvider.key` via `PUT /api/data/v1/streams/{id}`. This is useful for migrating between connector variants or replacing a broken connector.

```python
from domolibrary.auth.token import DomoTokenAuth
from domolibrary.classes.DomoDataset.core import DomoDataset

auth = DomoTokenAuth(
    domo_instance="my-instance",
    domo_access_token="my-token"
)

# Get the dataset (stream must be hydrated)
dataset = await DomoDataset.get_by_id(auth=auth, dataset_id="DATASET_ID")
await dataset.hydrate_schedule_state()

# Swap the connector type
await dataset.Stream.swap_connector(
    data_provider_key="domostats",
    transport_description="com.domo.connector.domostats",
    configuration=[
        {"name": "report", "value": "cards", "type": "string", "category": "METADATA"},
    ],
)

# The stream now uses the new connector
print(f"New connector: {dataset.Stream.data_provider_key}")
```

### Duplicating a Dataset

Create a copy of a dataset with its connector configuration:

```python
# Simple duplicate: same connector, new name
new_ds = await dataset.duplicate(new_name="My Dataset (Copy)")

# Duplicate with a different connector type
new_ds = await dataset.duplicate(
    new_name="My Dataset (DomoStats)",
    override_data_provider_key="domostats",
    override_transport_description="com.domo.connector.domostats",
    override_configuration=[
        {"name": "report", "value": "cards", "type": "string", "category": "METADATA"},
    ],
)

# Duplicate and run immediately
new_ds = await dataset.duplicate(new_name="My Dataset (Copy)", is_execute=True)
```

### Generating a Stream Update Body

Preview the body that would be sent for a stream update, without actually sending it:

```python
body = dataset.Stream.generate_update_body(
    data_provider_key="domostats",
    transport_description="com.domo.connector.domostats",
)
print(body)  # Preview the PUT body

# Then update manually if needed
await dataset.Stream.update(body)
```

### Connector Swap Gotchas

| Gotcha | Explanation |
|--------|-------------|
| **`transport.version` must be `"0"` on create** | Passing the source stream's version (e.g. `"0.180"`) causes a 500 error. Always use `"0"` for `POST /api/data/v1/streams` |
| **Internal config keys cause 500 on create** | `retry.retryNumber`, `updatemode.mode`, `_description_` must be stripped from `configuration` before POST. These exist on GET responses but break CREATE |
| **`dataProviderType` is sticky** | After swapping a stream's `dataProvider.key`, the dataset's `dataProviderType` metadata still shows the original connector. The stream's `dataProvider.key` is what matters for execution |
| **Account-required connectors** | Swapping to a connector that needs auth (e.g. governance, Snowflake) without providing `account_id` will succeed on the PUT but fail on execution with `AccountAssociationException` |
| **Built-in connectors reuse streams** | `POST /api/data/v1/streams` for built-in connectors (domostats) may return an existing stream_id instead of creating a new one. Workaround: create with a different connector first, then swap |

### The Connector Swap API Flow

```
1. GET  /api/data/v3/datasources/{datasetId}  → get streamId
2. GET  /api/data/v1/streams/{streamId}        → get current config
3. PUT  /api/data/v1/streams/{streamId}        → swap dataProvider.key + config
4. POST /api/data/v1/streams/{streamId}/executions → run the stream
```

---

## Troubleshooting

### Issue 1: "Property returns None but configuration has the value"

**Symptoms:**
```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="abc123")
stream.sql  # Returns None
stream.typed_config.query  # Has actual value
```

**Cause:** The unified property mapping may not include this specific connector variant.

**Solution:**
Fall back to typed_config for connector-specific access:
```python
sql = stream.sql or getattr(stream.typed_config, 'query', None)
```

### Issue 2: "Don't know which property to use for my connector"

**Symptoms:**
```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="new-connector-id")
# Not sure which properties are available
```

**Solution:**
Inspect the stream object and typed_config:
```python
print(f"Connector: {stream.data_provider_key}")
print(f"Available unified properties:")
print(f"  sql: {stream.sql}")
print(f"  database: {stream.database}")
print(f"  warehouse: {stream.warehouse}")
# ... check all properties

# Or inspect typed_config
print(f"\nTyped config attributes:")
for attr in dir(stream.typed_config):
    if not attr.startswith('_'):
        print(f"  {attr}: {getattr(stream.typed_config, attr, None)}")
```

### Issue 3: "Stream configuration seems empty"

**Symptoms:**
```python
stream = await DomoStream.get_by_id(auth=auth, stream_id="abc123")
stream.configuration  # Empty dict or minimal data
```

**Cause:** Stream may not be fully configured or credentials may be missing.

**Solution:**
Check stream status and configuration completeness:
```python
if not stream.configuration:
    print("❌ Stream has no configuration")
elif not stream.typed_config:
    print("❌ Stream configuration failed to parse")
else:
    print("✅ Stream configuration valid")
```

### Issue 4: "Can't distinguish between connector variants"

**Symptoms:**
```python
# Multiple Snowflake connectors: "snowflake", "snowflakekeypairauthentication", etc.
# Need to know which specific variant
```

**Solution:**
Use exact matching or check for variant-specific properties:
```python
# Exact match
is_snowflake_basic = stream.data_provider_key == "snowflake"
is_snowflake_keypair = stream.data_provider_key == "snowflakekeypairauthentication"

# Or check for variant-specific config
if hasattr(stream.typed_config, 'private_key_path'):
    print("Snowflake with keypair authentication")
elif hasattr(stream.typed_config, 'warehouse'):
    print("Snowflake with standard authentication")
```

### Issue 5: "Need to work with streams across many datasets"

**Symptoms:**
Need to audit or modify streams across entire instance.

**Solution:**
Build a stream inventory:
```python
async def build_stream_inventory():
    """Build inventory of all streams across datasets."""
    from domolibrary.classes.DomoDataset.manager import DomoDatasets

    datasets = DomoDatasets(auth=auth)
    all_datasets = await datasets.get(limit=1000)

    inventory = []
    for dataset in all_datasets:
        await dataset.Streams.get()
        for stream in dataset.Streams.streams:
            inventory.append({
                "stream_id": stream.id,
                "dataset_id": dataset.id,
                "dataset_name": dataset.name,
                "connector": stream.data_provider_key,
                "database": stream.database,
                "has_sql": stream.sql is not None
            })

    return inventory

# Usage
inventory = await build_stream_inventory()
print(f"Total streams: {len(inventory)}")

# Filter by connector
snowflake_streams = [s for s in inventory if "snowflake" in s["connector"]]
print(f"Snowflake streams: {len(snowflake_streams)}")
```

---

## Related Documentation

- [Federated & Published Entities](federated_and_published_entities.md) - Cross-instance data sharing
- [Dataset Operations](./) - Working with datasets (planned)
- [Usage Guides](../usage_guides/) - Practical guides for library features

---

## Summary

**Key Takeaways:**

1. **Streams connect external data sources to Domo datasets**
2. **Use unified properties** (`sql`, `database`, `warehouse`) for cross-connector access
3. **Check connector type** with `data_provider_key` for specific logic
4. **Handle None values** - not all properties apply to all connectors
5. **Cache stream retrieval** to minimize API calls
6. **100+ connector types** supported with consistent interface

**Quick Reference:**

| Task | Method |
|------|--------|
| Get stream | `DomoStream.get_by_id(auth, stream_id)` |
| Get dataset streams | `dataset.Streams.get()` |
| Access SQL query | `stream.sql` |
| Access database | `stream.database` |
| Check connector type | `stream.data_provider_key` |
| Access raw config | `stream.typed_config` |
| Swap connector type | `stream.swap_connector(data_provider_key, transport_description, ...)` |
| Generate update body | `stream.generate_update_body(data_provider_key, ...)` |
| Duplicate dataset | `dataset.duplicate(new_name, ...)` |

---

*For implementation details about stream configuration architecture, see `docs/design_patterns/stream-conformed-properties.md`.*
