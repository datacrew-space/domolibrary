# Federated and Published Entities in domolibrary

> **Last Updated:** 2026-01-14
> **Status:** ✅ Complete

## Table of Contents

1. [Overview](#overview)
2. [Core Concepts](#core-concepts)
3. [Architecture](#architecture)
4. [Working with Federated Entities](#working-with-federated-entities)
5. [Working with Published Entities](#working-with-published-entities)
6. [FederationContext API](#federationcontext-api)
7. [Publications and Subscriptions](#publications-and-subscriptions)
8. [Lineage Tracking](#lineage-tracking)
9. [Code Examples](#code-examples)
10. [API Reference](#api-reference)
11. [Best Practices](#best-practices)
12. [Troubleshooting](#troubleshooting)

---

## Overview

Domo supports **cross-instance data sharing** through two complementary mechanisms:

1. **Federation**: Generic capability for entities to reference or originate from another Domo instance
2. **Publishing/Subscription**: Domo Everywhere's specific implementation for sharing content across instances

This document explains how domolibrary models these concepts using a **composition pattern** with `FederationContext`.

### Key Distinctions

| Concept | Description | Use Case |
|---------|-------------|----------|
| **Federated Entity** | Any entity that exists across instances (generic) | Cards/datasets viewable in subscriber but sourced from publisher |
| **Published Entity** | Entity explicitly shared via Domo Everywhere (specific) | Subscribed datasets, cards, pages, or apps |
| **Subscription** | Connection between subscriber and publisher | Tracks what content is being received |
| **Publication** | Publisher's configuration of shared content | Defines what content is available to subscribers |
| **FederationContext** | Composition helper attached to any entity | Manages subscription discovery and publisher entity resolution |

---

## Core Concepts

### What is Federation?

**Federation** is the generic capability for entities to span multiple Domo instances. When you see a card or dataset in Instance A that actually comes from Instance B, that's federation in action.

**Key characteristics:**
- Entity has metadata pointing to original instance (detected via `is_federated` property)
- May or may not use Domo Everywhere subscriptions
- Can be detected via API responses (federated metadata fields like `isFederated`, `displayType`, `dataType`)
- Requires authentication to both instances for full access

### What is Publishing/Subscription?

**Publishing** is Domo Everywhere's specific implementation of federation through a managed subscription model.

**Key characteristics:**
- Publisher explicitly creates publications
- Subscribers accept invitations and create subscriptions
- Automatic synchronization of content
- Managed through Domo Everywhere interface
- Tracks subscription metadata and sync status

### The Relationship

```mermaid
graph TD
    A[Federation<br/>Generic Concept] --> B[Published Entity<br/>Specific Implementation]
    B --> C[Requires Subscription]
    C --> D[Links to Publication]
    D --> E[References Source Entity]

    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#ffe1e1
    style D fill:#e1ffe1
    style E fill:#f0e1ff
```

**Think of it this way:**
- **Federated** = "This came from somewhere else" (the what)
- **Published** = "This came via a subscription" (the how)

---

## Architecture

### Composition Pattern (Current Design)

domolibrary uses a **composition pattern** for federation support. Instead of separate class hierarchies for federated vs. non-federated entities, all entities use the same class with an optional `FederationContext` helper attached.

```mermaid
graph TB
    DomoEntity[DomoEntity<br/>id, auth, raw] --> DomoEntity_w_Lineage[DomoEntity_w_Lineage<br/>+ Lineage tracking<br/>+ Federation helper]
    DomoEntity_w_Lineage --> DomoCard[DomoCard<br/>Single class for all cards]
    DomoEntity_w_Lineage --> DomoDataset[DomoDataset<br/>Single class for all datasets]
    DomoEntity_w_Lineage --> DomoPage[DomoPage<br/>Single class for all pages]
    DomoEntity_w_Lineage --> DomoAppStudio[DomoAppStudio<br/>Single class for all apps]

    FederationContext[FederationContext<br/>Composition Helper] -.attaches to.-> DomoCard
    FederationContext -.attaches to.-> DomoDataset
    FederationContext -.attaches to.-> DomoPage
    FederationContext -.attaches to.-> DomoAppStudio

    style DomoEntity fill:#f9f9f9
    style DomoEntity_w_Lineage fill:#e1f5ff
    style FederationContext fill:#e1ffe1
    style DomoCard fill:#fff4e1
    style DomoDataset fill:#fff4e1
    style DomoPage fill:#fff4e1
    style DomoAppStudio fill:#fff4e1
```

### Class Capabilities

| Class | Capabilities | Key Properties/Methods |
|-------|-------------|------------------------|
| `DomoEntity` | Basic entity (id, auth, raw) | `from_dict()`, `get_by_id()`, `display_url` |
| `DomoEntity_w_Lineage` | + Lineage tracking, + Federation support | `Lineage`, `Federation`, `enable_federation_support()` |
| `FederationContext` | Composition helper for subscriptions/publications | `is_published`, `check_if_published()`, `ensure_subscription()`, `get_publisher_entity()` |

### How It Works

1. **Factory Pattern**: `DomoCard.get_by_id()` / `DomoDataset.get_by_id()` / etc. fetches entity metadata
2. **Federation Detection**: `_is_federated()` checks metadata for federation indicators
3. **Helper Attachment**: If federated, `enable_federation_support()` attaches a `FederationContext`
4. **Subscription Discovery**: `FederationContext.check_if_published()` uses `PublishResolver` to find subscriptions
5. **Publisher Resolution**: `FederationContext.get_publisher_entity()` retrieves the source entity

### Detection Logic

Entities are classified as federated based on API response metadata:

```python
# For Cards
@staticmethod
def _is_federated(obj: dict) -> bool:
    # Check explicit flag
    if obj.get("isFederated") is True:
        return True

    # Check datasources for federation indicators
    for ds in obj.get("datasources", []):
        display_type = ds.get("displayType", "").upper()
        data_type = ds.get("dataType", "").upper()
        provider_type = ds.get("providerType", "").upper()

        if any("FEDERAT" in t for t in [display_type, data_type, provider_type]):
            return True
    return False

# For Datasets - uses shared utility
from domolibrary.utils.federation_utils import is_federated_dataset
```

### Key Design Principles

1. **Single Class Per Entity Type**: No separate `FederatedDomoCard` class - just `DomoCard` with optional `Federation` helper
2. **Composition Over Inheritance**: Federation support via `FederationContext` helper, not class hierarchy
3. **Lazy Subscription Discovery**: Subscriptions only resolved when explicitly requested
4. **Cached State**: `FederationContext` caches subscription, publication, and publisher entity

---

## Working with Federated Entities

### Detecting Federated Entities

```python
import asyncio
from domolibrary.auth.token import DomoTokenAuth
from domolibrary.classes.DomoCard.core import DomoCard

async def check_if_federated():
    auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="your-token"
    )

    # Get card - factory handles all types
    card = await DomoCard.get_by_id(auth=auth, card_id="abc123")

    # Check the property
    if card.is_federated:
        print(f"✅ Card {card.id} is federated")
        # Federation helper is auto-attached
        assert card.Federation is not None
    else:
        print(f"❌ Card {card.id} is NOT federated")

asyncio.run(check_if_federated())
```

### Checking Publish State

```python
async def check_publish_state():
    auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    # Auth retrieval function for publisher
    def get_parent_auth(publisher_domain: str) -> DomoAuth:
        token = get_token_from_vault(publisher_domain)
        return DomoTokenAuth(
            domo_instance=publisher_domain.replace(".domo.com", ""),
            domo_access_token=token
        )

    # Get card with publish check enabled
    card = await DomoCard.get_by_id(
        auth=auth,
        card_id="federated-card-id",
        check_if_published=True,  # Enable publish discovery
        parent_auth_retrieval_fn=get_parent_auth,  # Required for publish check
    )

    # Check if published (has active subscription)
    if card.Federation and card.Federation.is_published:
        print(f"✅ Card is published via subscription")
        print(f"   Subscription ID: {card.Federation.subscription.id}")
    elif card.is_federated:
        print(f"⚠️ Card is federated but not through a managed subscription")
    else:
        print(f"❌ Card is local to this instance")
```

### Retrieving Publisher Entity

```python
async def get_publisher_entity():
    auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    def get_parent_auth(publisher_domain: str) -> DomoAuth:
        return DomoTokenAuth(
            domo_instance=publisher_domain.replace(".domo.com", ""),
            domo_access_token=get_token_from_vault(publisher_domain)
        )

    # Get federated card with publish check
    card = await DomoCard.get_by_id(
        auth=auth,
        card_id="federated-card-id",
        check_if_published=True,
        parent_auth_retrieval_fn=get_parent_auth,
    )

    if card.Federation and card.Federation.is_published:
        # Get the publisher entity
        publisher_card = await card.Federation.get_publisher_entity(
            parent_auth=get_parent_auth(card.Federation.subscription.publisher_domain)
        )

        print(f"Subscriber card: {card.id} on {card.auth.domo_instance}")
        print(f"Publisher card: {publisher_card.id} on {publisher_card.auth.domo_instance}")
```

### Parent Auth Retrieval Function

The `parent_auth_retrieval_fn` is critical for cross-instance operations. It must return a `DomoAuth` object for the publisher instance:

```python
from domolibrary.auth.token import DomoTokenAuth

# Synchronous retrieval function
def get_parent_auth(publisher_domain: str) -> DomoAuth:
    """Retrieve authentication for publisher instance.

    Args:
        publisher_domain: Full domain like "publisher-instance.domo.com"

    Returns:
        DomoAuth for the publisher instance
    """
    # Extract instance name
    instance = publisher_domain.replace(".domo.com", "")

    # Retrieve credentials from secure storage
    token = get_token_from_vault(instance)

    return DomoTokenAuth(
        domo_instance=instance,
        domo_access_token=token
    )

# Async retrieval function (also supported)
async def get_parent_auth_async(publisher_domain: str) -> DomoAuth:
    """Async variant for credential retrieval."""
    instance = publisher_domain.replace(".domo.com", "")
    token = await async_get_token_from_vault(instance)

    return DomoTokenAuth(
        domo_instance=instance,
        domo_access_token=token
    )
```

---

## Working with Published Entities

### Understanding the Composition Pattern

Published entities use `FederationContext` as a composition helper rather than a separate inheritance branch. Every entity class (`DomoCard`, `DomoDataset`, `DomoPage`, `DomoAppStudio`) can opt-in to federation support via the `enable_federation_support()` method.

**Important**: When `parent_auth` or `parent_auth_retrieval_fn` is passed to `get_by_id()`, it is stored in the `Publish` helper's `_parent_auth` or `_parent_auth_fn` fields. This allows `Lineage.get()` to automatically access publisher authentication without requiring it to be passed again.

```python
from domolibrary.classes.DomoCard.core import DomoCard
from domolibrary.classes.subentity.lineage.federation_context import FederationContext

# Federation support is automatically enabled in __post_init__ for all entities
card = await DomoCard.get_by_id(auth=auth, card_id="123")

# Federation helper is always available
assert card.Federation is not None
assert isinstance(card.Federation, FederationContext)

# Check publish state
if card.is_federated:
    # For federated cards, check if published
    is_published = await card.Federation.check_if_published(
        retrieve_parent_auth_fn=get_parent_auth,
        entity_type="CARD",
        entity_id=card.id,
    )
```

### Automatic Publish Detection on get_by_id

The easiest way to work with published entities is to provide `parent_auth_retrieval_fn` when fetching:

```python
async def get_card_with_publish_info():
    """Get a card with automatic publish state detection."""
    auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    def get_parent_auth(domain: str) -> DomoAuth:
        return DomoTokenAuth(
            domo_instance=domain.replace(".domo.com", ""),
            domo_access_token=get_token(domain)
        )

    # Pass parent_auth_retrieval_fn - auto-enables check_if_published
    card = await DomoCard.get_by_id(
        auth=auth,
        card_id="card-id",
        parent_auth_retrieval_fn=get_parent_auth,  # This enables auto-detection
    )

    # Federation helper is now hydrated with subscription info if published
    if card.Federation.is_published:
        print(f"Card is published!")
        print(f"  Subscription: {card.Federation.subscription.id}")
        print(f"  Publisher: {card.Federation.subscription.publisher_domain}")

        # Get publisher entity
        publisher_card = await card.Federation.get_publisher_entity(
            parent_auth=get_parent_auth(card.Federation.subscription.publisher_domain)
        )
```

### Manual Publish Discovery

You can also manually discover subscriptions:

```python
async def manual_publish_discovery():
    """Manually check if an entity is published."""
    auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    # Get card without publish check
    card = await DomoCard.get_by_id(auth=auth, card_id="card-id")

    # Only check publish state for federated entities
    if card.is_federated:
        # Ensure subscription is resolved
        subscription = await card.Federation.ensure_subscription(
            retrieve_parent_auth_fn=get_parent_auth,
            entity_type="CARD",
            entity_id=card.id,
        )

        if subscription:
            print(f"Published via: {subscription.id}")

            # Get parent publication
            publication = await card.Federation.get_parent_publication(
                parent_auth=get_parent_auth(subscription.publisher_domain)
            )
            print(f"Publication: {publication.name}")
```

### Key Differences from Legacy Pattern

| Aspect | Old Pattern (Legacy) | Current Pattern |
|--------|-------------------------|-----------------|
| Class structure | `FederatedDomoCard`, `DomoPublishCard` | Single `DomoCard` class |
| Federation check | `isinstance(card, FederatedDomoCard)` | `card.is_federated` property |
| Publish helper | `card.Publish` | `card.Federation` |
| Subscription access | `card.get_subscription()` | `card.Federation.ensure_subscription()` |
| Publisher entity | `card.get_federated_parent()` | `card.Federation.get_publisher_entity()` |

---

## FederationContext API

### Overview

`FederationContext` is the composition helper that manages publish/subscription state for any entity. It is defined in `src/domolibrary/classes/subentity/lineage/federation_context.py`.

### Creating FederationContext

```python
from domolibrary.classes.subentity.lineage.federation_context import FederationContext

# Option 1: Attached to an entity (normal usage)
card = await DomoCard.get_by_id(auth=auth, card_id="123")
federation = card.Federation  # Auto-attached

# Option 2: Standalone for probing (without full entity)
federation = FederationContext.from_entity_id(
    auth=subscriber_auth,
    entity_id="123",
    entity_type="CARD",
)
```

### Key Properties

| Property | Type | Description |
|----------|------|-------------|
| `parent` | `DomoEntity_w_Lineage | None` | The entity this helper is attached to |
| `subscription` | `DomoSubscription | None` | Cached subscription if published |
| `parent_publication` | `DomoPublication | None` | Cached parent publication |
| `publisher_entity` | `DomoEntity_w_Lineage | None` | Cached publisher-side entity |
| `is_published` | `bool` | True if subscription has been resolved |

### Key Methods

#### `check_if_published()`

Discovers whether the entity participates in a subscription.

```python
is_published = await federation.check_if_published(
    retrieve_parent_auth_fn=get_parent_auth,  # Required
    entity_type="CARD",                        # Entity type string
    entity_id="123",                           # Optional if attached to parent
    session=httpx_session,                     # Optional
    debug_api=False,                           # Optional
    max_subscriptions_to_check=None,           # Optional limit
)
```

#### `ensure_subscription()`

Idempotently resolves and caches the subscription. Safe to call multiple times.

```python
subscription = await federation.ensure_subscription(
    retrieve_parent_auth_fn=get_parent_auth,  # Optional if previously set
    parent_auth=publisher_auth,               # Alternative to retrieval fn
    entity_type="CARD",                       # Optional if previously set
    entity_id="123",                          # Optional if attached to parent
)
```

#### `get_parent_publication()`

Fetches and caches the parent publication from the publisher instance.

```python
publication = await federation.get_parent_publication(
    parent_auth=publisher_auth,  # Optional if retrieval fn is set
)
```

#### `get_publisher_entity()`

Retrieves the publisher-side entity. Requires subscription to be resolved first.

```python
publisher_entity = await federation.get_publisher_entity(
    parent_auth=publisher_auth,
    context=route_context,  # Optional
)
```

#### `get_publisher_auth()`

Convenience method to resolve publisher authentication.

```python
pub_auth = await federation.get_publisher_auth(
    parent_auth=optional_override,  # Uses cached or calls retrieval fn
)
```

### Complete Usage Example

```python
async def complete_federation_workflow():
    auth = DomoTokenAuth(domo_instance="subscriber", domo_access_token="...")

    def get_parent_auth(domain: str) -> DomoAuth:
        return DomoTokenAuth(
            domo_instance=domain.replace(".domo.com", ""),
            domo_access_token=get_token(domain)
        )

    # Get entity
    card = await DomoCard.get_by_id(auth=auth, card_id="abc123")

    # Check federation
    if not card.is_federated:
        print("Card is local")
        return

    # Discover subscription
    await card.Federation.check_if_published(
        retrieve_parent_auth_fn=get_parent_auth,
        entity_type="CARD",
    )

    if not card.Federation.is_published:
        print("Federated but no subscription found")
        return

    # Get publisher details
    publication = await card.Federation.get_parent_publication()
    publisher_card = await card.Federation.get_publisher_entity()

    print(f"Published via: {publication.name}")
    print(f"Publisher card: {publisher_card.id} on {publisher_card.auth.domo_instance}")
```

### Publication Structure

```mermaid
classDiagram
    class DomoPublication {
        +str id
        +str name
        +str description
        +bool is_v2
        +list contents
        +get_by_id()
        +get_content_details()
        +create_publication()
        +update_publication()
    }

    class DomoPublication_Content {
        +str content_id
        +str entity_type
        +str entity_id
        +str entity_domain
        +get_entity()
    }

    DomoPublication "1" --> "*" DomoPublication_Content : contains
```

### Subscription Structure

```mermaid
classDiagram
    class DomoSubscription {
        +str id
        +str publisher_domain
        +str subscriber_domain
        +datetime created_dt
        +DomoPublication parent_publication
        +get_by_id()
        +get_parent_publication()
        +get_content_details()
    }

    class DomoEverywhere {
        +list subscriptions
        +list publications
        +get_subscriptions()
        +get_publications()
        +accept_invite_by_id()
    }

    DomoEverywhere "1" --> "*" DomoSubscription : manages
    DomoSubscription --> DomoPublication : references
```

### Discovery Workflow

```mermaid
sequenceDiagram
    participant User
    participant DomoEverywhere
    participant Subscription
    participant Publication
    participant Entity

    User->>DomoEverywhere: get_subscriptions()
    DomoEverywhere->>Subscription: Retrieve all subscriptions
    Subscription-->>DomoEverywhere: List of subscriptions

    User->>Subscription: get_parent_publication(parent_auth)
    Subscription->>Publication: Fetch from publisher
    Publication-->>Subscription: Publication details

    User->>Publication: get_content_details()
    Publication->>Entity: Retrieve entity metadata
    Entity-->>Publication: Entity details
    Publication-->>User: Complete content information
```

### Creating Publications

```python
from domolibrary.classes.DomoEverywhere.core import DomoPublication

async def create_new_publication():
    """Create a publication on publisher instance"""
    publisher_auth = DomoTokenAuth(
        domo_instance="publisher-instance",
        domo_access_token="publisher-token"
    )

    # Define content to publish
    content = {
        "domain": publisher_auth.domo_instance,
        "domoObjectId": "dataset-or-card-id",
        "type": "DATASET",  # or "CARD", "PAGE", "DATA_APP"
    }

    # Create publication
    publication = await DomoPublication.create_publication(
        auth=publisher_auth,
        name="My Published Dataset",
        description="Shared dataset for reporting",
        content=[content],
    )

    print(f"Created publication: {publication.id}")
    return publication
```

### Accepting Subscription Invitations

```python
async def accept_invitation(invitation_id: str):
    """Accept a subscription invitation"""
    subscriber_auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    domo_everywhere = DomoEverywhere(auth=subscriber_auth)

    # Accept the invitation
    subscription = await domo_everywhere.accept_invite_by_id(
        invitation_id=invitation_id
    )

    print(f"Accepted! Subscription ID: {subscription.id}")
    return subscription
```

---

## Lineage Tracking

### How Lineage Works

Lineage tracking in domolibrary follows a consistent pattern: **lineage tracing only applies to datasets and dataflows** at the API level. The lineage subclasses (`DomoLineage_Card`, `DomoLineage_Page`, `DomoLineage_Dataset`, etc.) exist to adapt **how** we reach datasets/dataflows before calling the datacenter lineage API:

- **Datasets/Dataflows**: Direct call to `get_datacenter_lineage` (via `DomoLineage_Dataset._get_entity_lineage`)
- **Cards**: Extract the datasources that power the card, then call `get_datacenter_lineage` for each
- **Pages/AppStudio**: Get cards first, then for each card extract datasources, then call `get_datacenter_lineage`

### Lineage in Federated Entities

All entities support lineage tracking through the `DomoEntity_w_Lineage` base class:

```python
from domolibrary.classes.DomoDataset.core import DomoDataset

async def trace_dataset_lineage():
    """Trace upstream and downstream dependencies"""
    auth = DomoTokenAuth(
        domo_instance="my-instance",
        domo_access_token="my-token"
    )

    dataset = await DomoDataset.get_by_id(
        auth=auth,
        dataset_id="dataset-id"
    )

    # Get upstream dependencies (inputs)
    upstream = await dataset.Lineage.get_upstream()
    print(f"Upstream datasets: {len(upstream)}")
    for ds in upstream:
        print(f"  - {ds.id}: {ds.name}")

    # Get downstream dependencies (outputs)
    downstream = await dataset.Lineage.get_downstream()
    print(f"Downstream cards: {len(downstream)}")
    for card in downstream:
        print(f"  - {card.id}: {card.title}")
```

### Lineage Across Instances

Lineage tracking becomes more complex with federated entities:

```mermaid
graph LR
    A[Publisher Dataset] -->|federated| B[Subscriber Dataset]
    B -->|input to| C[Subscriber Dataflow]
    C -->|output to| D[Subscriber Card]

    style A fill:#e1ffe1
    style B fill:#ffe1e1
    style C fill:#e1f5ff
    style D fill:#fff4e1
```

**Key points:**
- Subscriber sees lineage within their instance
- Federated parent requires additional API calls with publisher auth
- Use `FederationContext.get_publisher_entity()` to trace across instances

For **published** entities, domolibrary provides a streamlined path:

1. **Subscription Discovery**: `FederationContext.ensure_subscription()` delegates to `PublishResolver` (in `base.publish_resolver`) to discover the backing subscription by scanning subscription summaries and matching subscriber entity IDs.

2. **Publisher Entity Resolution**: `FederationContext.get_publisher_entity()` uses the resolved subscription to fetch the publisher-side entity.

3. **Cross-Instance Lineage**: Once you have the publisher entity, call its `Lineage.get_upstream()` to trace publisher-side dependencies.

This design separates concerns:
- **PublishResolver**: Handles subscription discovery and publisher-entity resolution (in `base` layer)
- **FederationContext**: Manages publish state and publisher entity caching (in `classes/subentity` layer)
- **Lineage subclasses**: Handle entity-specific traversal to reach datasets/dataflows
- **`get_datacenter_lineage`**: The core API call that returns actual dependency relationships

### Complete Lineage Workflow

```python
import httpx
from domolibrary.client.context import RouteContext
from domolibrary.classes.DomoCard.core import DomoCard
from domolibrary.auth.token import DomoTokenAuth

async def full_lineage_trace(card_id: str, parent_auth_fn):
    """Complete lineage trace including federated and published sources."""
    # Use RouteContext for session reuse across all nested entity fetches
    async with httpx.AsyncClient() as session:
        context = RouteContext(session=session)

        subscriber_auth = DomoTokenAuth(
            domo_instance="subscriber-instance",
            domo_access_token="subscriber-token",
        )

        # Get the card with auto publish detection
        card = await DomoCard.get_by_id(
            auth=subscriber_auth,
            card_id=card_id,
            parent_auth_retrieval_fn=parent_auth_fn,
            context=context,
        )

        # Get upstream datasets in the subscriber instance
        upstream_datasets = await card.Lineage.get_upstream(context=context)

        for dataset in upstream_datasets:
            print(f"Dataset: {dataset.id}")

            # Check for federated published datasets using composition pattern
            if dataset.is_federated and dataset.Federation.is_published:
                print("  ↳ Published dataset! Tracing to publisher...")

                # Get publisher entity via Federation helper
                publisher_ds = await dataset.Federation.get_publisher_entity(
                    parent_auth=parent_auth_fn(
                        dataset.Federation.subscription.publisher_domain
                    )
                )

                # Get publisher's lineage
                publisher_upstream = await publisher_ds.Lineage.get_upstream()
                print(f"  ↳ Publisher upstream: {len(publisher_upstream)} dependencies")
                for dep in publisher_upstream:
                    print(f"    - {dep.id}: {dep.name}")

            elif dataset.is_federated:
                print("  ↳ Federated but no subscription found")

            else:
                print("  ↳ Local dataset")
```

### Simplified Cross-Instance Lineage

Pass `parent_auth_retrieval_fn` to `get_by_id()` for automatic publish detection:

```python
import httpx
from domolibrary.client.context import RouteContext

async def cross_instance_lineage_example(card_id: str, parent_auth_fn):
    """Simplified cross-instance lineage using automatic resolution."""
    # Use RouteContext for session reuse across all nested entity fetches
    async with httpx.AsyncClient() as session:
        context = RouteContext(session=session)

        # Get the published card with parent_auth_retrieval_fn
        card = await DomoCard.get_by_id(
            auth=auth,
            card_id=card_id,
            parent_auth_retrieval_fn=parent_auth_fn,
            context=context,  # Session reused for all nested calls
        )

        # get() automatically detects published entities and uses get_federated_lineage
        # parent_auth is automatically retrieved from card.Publish helper
        full_lineage = await card.Lineage.get(
            is_expand_lineage=True,
            context=context,  # Session reused for all lineage expansion
        )

        print(f"Total lineage items: {len(full_lineage)}")
        for item in full_lineage:
            print(f"  {item.type}: {item.id} (instance: {item.auth.domo_instance})")
```

---

## Code Examples

### Example 1: Detect and Classify Entities

```python
import asyncio
from domolibrary.auth.token import DomoTokenAuth
from domolibrary.classes.DomoCard.core import DomoCard

async def classify_cards(card_ids: list[str]):
    """Classify multiple cards by federation status using composition pattern"""
    auth = DomoTokenAuth(
        domo_instance="my-instance",
        domo_access_token="my-token"
    )

    for card_id in card_ids:
        card = await DomoCard.get_by_id(auth=auth, card_id=card_id)

        # Use property-based detection (not isinstance)
        if card.is_federated:
            card_type = "Federated"
        else:
            card_type = "Local"

        print(f"{card_id}: {card_type} - {card.title}")

# Run
asyncio.run(classify_cards([
    "local-card-id",
    "federated-card-id",
]))
```

### Example 2: Subscription Discovery

```python
from domolibrary.classes.DomoEverywhere.core import DomoEverywhere

async def discover_subscription_content():
    """Discover all content from subscriptions"""
    subscriber_auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    # Publisher auth retrieval function
    def get_pub_auth(publisher_domain: str):
        return DomoTokenAuth(
            domo_instance=publisher_domain.replace(".domo.com", ""),
            domo_access_token=get_publisher_token(publisher_domain)
        )

    # Get all subscriptions
    domo_everywhere = DomoEverywhere(auth=subscriber_auth)
    await domo_everywhere.get_subscriptions()

    # For each subscription, get publication details
    for subscription in domo_everywhere.subscriptions:
        print(f"\n📦 Subscription: {subscription.name}")
        print(f"   Publisher: {subscription.publisher_domain}")

        # Get parent publication
        await subscription.get_parent_publication(
            parent_auth_retrieval_fn=get_pub_auth
        )

        # Get content details
        content_details = await subscription.get_content_details(
            parent_auth=get_pub_auth(subscription)
        )

        print(f"   Content items: {len(content_details)}")
        for content in content_details:
            print(f"   - {content.entity_type}: {content.entity_id}")
```

### Example 3: Validate Dataset Schema Across Instances

```python
from domolibrary.classes.DomoDataset.core import DomoDataset

async def validate_federated_schema(subscriber_dataset_id: str, parent_auth_fn):
    """Verify subscriber dataset schema matches publisher"""
    subscriber_auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    # Get subscriber dataset with publish check enabled
    subscriber_ds = await DomoDataset.get_by_id(
        auth=subscriber_auth,
        dataset_id=subscriber_dataset_id,
        check_if_published=True,
        parent_auth_retrieval_fn=parent_auth_fn,
    )

    # Check if federated and published
    if not subscriber_ds.is_federated:
        print("❌ Dataset is not federated")
        return False

    if not subscriber_ds.Federation.is_published:
        print("⚠️ Dataset is federated but no subscription found")
        return False

    # Get parent dataset via FederationContext
    parent_ds = await subscriber_ds.Federation.get_publisher_entity(
        parent_auth=parent_auth_fn(subscriber_ds.Federation.subscription.publisher_domain)
    )

    # Get schemas
    await subscriber_ds.Schema.get()
    await parent_ds.Schema.get()

    # Compare column counts
    sub_cols = len(subscriber_ds.Schema.columns)
    pub_cols = len(parent_ds.Schema.columns)

    print(f"Subscriber columns: {sub_cols}")
    print(f"Publisher columns: {pub_cols}")

    if sub_cols == pub_cols:
        print("✅ Schema column counts match")

        # Compare column names
        sub_col_names = {col.name for col in subscriber_ds.Schema.columns}
        pub_col_names = {col.name for col in parent_ds.Schema.columns}

        if sub_col_names == pub_col_names:
            print("✅ Schema column names match")
            return True
        else:
            print("❌ Schema column names differ")
            print(f"   Missing in subscriber: {pub_col_names - sub_col_names}")
            print(f"   Extra in subscriber: {sub_col_names - pub_col_names}")
    else:
        print("❌ Schema column counts differ")

    return False
```

### Example 4: Bulk Lineage Analysis

```python
from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.routes.dataset import core as dataset_routes_core

async def analyze_all_federated_lineage():
    """Analyze lineage for all federated entities"""
    subscriber_auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    # Get all datasets using the route directly
    res = await dataset_routes_core.search_datasets(auth=subscriber_auth)

    all_datasets = [
        DomoDataset.from_dict(auth=subscriber_auth, obj=obj)
        for obj in res.response
    ]

    federated_count = 0
    lineage_summary = []

    for dataset in all_datasets:
        # Use property-based check instead of isinstance
        if dataset.is_federated:
            federated_count += 1

            # Get downstream cards
            downstream = await dataset.Lineage.get_downstream()

            lineage_summary.append({
                "dataset_id": dataset.id,
                "dataset_name": dataset.name,
                "downstream_count": len(downstream),
                "downstream_cards": [card.id for card in downstream]
            })

    print(f"Total datasets: {len(all_datasets)}")
    print(f"Federated datasets: {federated_count}")
    print(f"\nDatasets with downstream dependencies: {len(lineage_summary)}")

    # Sort by most downstream dependencies
    lineage_summary.sort(key=lambda x: x["downstream_count"], reverse=True)

    print("\nTop 10 most-used federated datasets:")
    for i, item in enumerate(lineage_summary[:10], 1):
        print(f"{i}. {item['dataset_name']}: {item['downstream_count']} cards")
```

### Example 5: Cross-Instance Data Quality Check

```python
from domolibrary.classes.DomoDataset.core import DomoDataset

async def compare_data_freshness(dataset_id: str, parent_auth_fn):
    """Compare data update times between subscriber and publisher"""
    subscriber_auth = DomoTokenAuth(
        domo_instance="subscriber-instance",
        domo_access_token="subscriber-token"
    )

    # Get subscriber dataset with publish check
    sub_dataset = await DomoDataset.get_by_id(
        auth=subscriber_auth,
        dataset_id=dataset_id,
        check_if_published=True,
        parent_auth_retrieval_fn=parent_auth_fn,
    )

    if not sub_dataset.is_federated:
        print("Dataset is not federated")
        return

    if not sub_dataset.Federation.is_published:
        print("Dataset has no active subscription")
        return

    # Get publisher dataset via FederationContext
    pub_dataset = await sub_dataset.Federation.get_publisher_entity(
        parent_auth=parent_auth_fn(sub_dataset.Federation.subscription.publisher_domain)
    )

    # Compare update times
    sub_updated = sub_dataset.raw.get("lastUpdated")
    pub_updated = pub_dataset.raw.get("lastUpdated")

    print(f"Dataset: {sub_dataset.name}")
    print(f"Subscriber last updated: {sub_updated}")
    print(f"Publisher last updated: {pub_updated}")

    if sub_updated and pub_updated:
        from datetime import datetime
        sub_dt = datetime.fromtimestamp(sub_updated / 1000)
        pub_dt = datetime.fromtimestamp(pub_updated / 1000)

        delta = (pub_dt - sub_dt).total_seconds() / 3600  # hours

        if delta > 24:
            print(f"⚠️  Subscriber data is {delta:.1f} hours behind publisher")
        else:
            print(f"✅ Data is relatively fresh ({delta:.1f} hours lag)")
```

---

## API Reference

### DomoEntity_w_Lineage (Base Class)

```python
@dataclass
class DomoEntity_w_Lineage(DomoEntity, ABC):
    """Entity with lineage tracking and federation support.

    All entity classes (DomoCard, DomoDataset, DomoPage, DomoAppStudio)
    inherit from this base class.
    """

    Lineage: DomoLineage | None = field(default=None, repr=False)
    Federation: FederationContext | None = field(default=None, repr=False)

    def enable_federation_support(self) -> FederationContext:
        """Ensure this entity has an attached FederationContext helper.

        Called automatically in __post_init__ for all entities.
        Safe to call multiple times - returns existing helper if already attached.

        Returns:
            FederationContext attached to this entity
        """

    @classmethod
    async def probe_is_published(
        cls,
        entity_id: str,
        subscriber_auth: DomoAuth,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        max_subscriptions_to_check: int | None = None,
    ) -> FederationContext:
        """Check if entity is published without loading full entity.

        Returns:
            FederationContext with subscription info if published
        """
```

### FederationContext

```python
@dataclass
class FederationContext:
    """Composition helper for entity publish/subscription state.

    Location: src/domolibrary/classes/subentity/lineage/federation_context.py
    """

    parent: DomoEntity_w_Lineage | None = field(repr=False, default=None)
    subscription: DomoSubscription | None = field(repr=False, default=None)
    parent_publication: DomoPublication | None = field(repr=False, default=None)
    publisher_entity: DomoEntity_w_Lineage | None = field(repr=False, default=None)

    @property
    def is_published(self) -> bool:
        """True if subscription has been resolved."""

    @classmethod
    def from_entity_id(
        cls,
        *,
        auth: DomoAuth,
        entity_id: str,
        entity_type: str,
    ) -> "FederationContext":
        """Create standalone context for probing without full entity."""

    async def check_if_published(
        self,
        *,
        retrieve_parent_auth_fn: Callable[[str], DomoAuth | Awaitable[DomoAuth]],
        entity_type: str,
        entity_id: str | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        max_subscriptions_to_check: int | None = None,
    ) -> bool:
        """Discover whether entity participates in a subscription."""

    async def ensure_subscription(
        self,
        *,
        retrieve_parent_auth_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        session: httpx.AsyncClient | None = None,
    ) -> DomoSubscription | None:
        """Idempotently resolve and cache subscription. Safe to call multiple times."""

    async def get_parent_publication(
        self,
        *,
        parent_auth: DomoAuth | None = None,
    ) -> DomoPublication:
        """Fetch and cache parent publication from publisher instance."""

    async def get_publisher_entity(
        self,
        *,
        parent_auth: DomoAuth | None = None,
        context: RouteContext | None = None,
    ) -> DomoEntity_w_Lineage:
        """Fetch and cache publisher-side entity."""

    async def get_publisher_auth(
        self,
        parent_auth: DomoAuth | None = None,
    ) -> DomoAuth:
        """Resolve publisher authentication."""
```

### DomoCard

```python
@dataclass
class DomoCard(DomoCard_Default):
    """Single card class for all cards (local and federated)."""

    @property
    def is_federated(self) -> bool:
        """Check if card is federated based on metadata."""

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        card_id: str,
        check_if_published: bool = True,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        max_subscriptions_to_check: int | None = None,
        debug_api: bool = False,
        session: httpx.AsyncClient | None = None,
        return_raw: bool = False,
        **kwargs,
    ) -> "DomoCard":
        """Get card by ID with optional publish state detection.

        If parent_auth_retrieval_fn is provided, automatically checks
        publish state and hydrates Federation helper.
        """
```

### DomoDataset

```python
@dataclass
class DomoDataset(DomoDataset_Default):
    """Single dataset class for all datasets (local and federated)."""

    @property
    def is_federated(self) -> bool:
        """Check if dataset is federated based on metadata."""

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        dataset_id: str,
        check_if_published: bool = True,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        max_subscriptions_to_check: int | None = None,
        debug_api: bool = False,
        **kwargs,
    ) -> "DomoDataset":
        """Get dataset by ID with optional publish state detection."""
```

### DomoPublication

```python
@dataclass
class DomoPublication(DomoEntity_w_Lineage):
    """Publication on publisher instance.

    Location: domolibrary/classes/DomoEverywhere/core.py
    """

    id: str
    name: str
    description: str
    is_v2: bool
    content: list[DomoPublication_Content]

    @classmethod
    async def get_by_id(
        cls,
        publication_id: str,
        auth: DomoAuth,
        **kwargs,
    ) -> "DomoPublication":
        """Retrieve publication by ID."""

    async def get_content_details(
        self,
        subscriber_domain: str,
        **kwargs,
    ):
        """Get content mapping between publisher and subscriber."""

    async def get_publication_entity_by_subscriber_entity(
        self,
        subscriber_domain: str,
        subscriber: DomoEntity_w_Lineage,
        **kwargs,
    ) -> DomoEntity_w_Lineage:
        """Find publisher entity matching subscriber entity."""
```

    @classmethod
    async def create_publication(
        cls,
        auth: DomoAuth,
        name: str,
        description: str,
        content: list[dict],
        **kwargs
    ) -> "DomoPublication":
        """Create a new publication"""

    async def update_publication(
        self,
        name: str | None = None,
        description: str | None = None,
        content: list[dict] | None = None,
        **kwargs
    ) -> "DomoPublication":
        """Update existing publication"""
```

### DomoSubscription

```python
@dataclass
class DomoSubscription(DomoEntity):
    """Subscription on subscriber instance."""

    id: str
    name: str
    publisher_domain: str
    subscriber_domain: str
    created_dt: datetime
    parent_publication: DomoPublication | None

    @classmethod
    async def get_by_id(
        cls,
        auth: DomoAuth,
        subscription_id: str,
        **kwargs
    ) -> "DomoSubscription":
        """Retrieve subscription by ID"""

    async def get_parent_publication(
        self,
        parent_auth: DomoAuth | None = None,
        parent_auth_retrieval_fn: Callable | None = None,
        **kwargs
    ) -> DomoPublication:
        """Retrieve parent publication from publisher"""

    async def get_content_details(
        self,
        parent_auth: DomoAuth | None = None,
        **kwargs
    ) -> list[DomoPublication_Content]:
        """Get details about subscribed content"""
```

### DomoEverywhere

```python
@dataclass
class DomoEverywhere:
    """Manager for publications and subscriptions."""

    auth: DomoAuth
    subscriptions: list[DomoSubscription] = field(default_factory=list)
    publications: list[DomoPublication] = field(default_factory=list)

    async def get_subscriptions(self, **kwargs) -> list[DomoSubscription]:
        """Retrieve all subscriptions"""

    async def get_publications(self, **kwargs) -> list[DomoPublication]:
        """Retrieve all publications"""

    async def search_publications(
        self,
        search_term: str,
        **kwargs
    ) -> list[DomoPublication]:
        """Search for publications by name"""

    async def get_subscription_invitations(self, **kwargs):
        """Get pending subscription invitations"""

    async def accept_invite_by_id(
        self,
        invitation_id: str,
        **kwargs
    ) -> DomoSubscription:
        """Accept a subscription invitation"""
```

---

## Best Practices

### 1. **Use Property-Based Detection, Not isinstance**

With the composition pattern, use the `is_federated` property:

```python
# ✅ Correct - use property-based detection
card = await DomoCard.get_by_id(auth=auth, card_id=card_id)
if card.is_federated:
    # Handle federated card

# ❌ Incorrect - FederatedDomoCard doesn't exist as a separate class
if isinstance(card, FederatedDomoCard):
    pass  # This won't work!
```

**Why:** The composition pattern uses properties and helpers, not class hierarchies.

### 2. **Handle Both Local and Federated Entities**

Always check entity status before using federation-specific methods:

```python
# ✅ Correct - check property, use Federation helper
card = await DomoCard.get_by_id(
    auth=auth,
    card_id=card_id,
    parent_auth_retrieval_fn=get_auth,  # Enables auto-detection
)

if card.is_federated and card.Federation.is_published:
    publisher = await card.Federation.get_publisher_entity()
else:
    print("Card is local or not published")

# ❌ Incorrect - assumes all federated cards have subscriptions
await card.Federation.get_publisher_entity()  # May fail if not published
```

### 3. **Secure Publisher Authentication**

Never hardcode publisher credentials:

```python
# ✅ Correct - retrieve from secure storage
def get_publisher_auth(publisher_domain: str) -> DomoAuth:
    instance = publisher_domain.replace(".domo.com", "")
    token = retrieve_from_vault(instance)
    return DomoTokenAuth(
        domo_instance=instance,
        domo_access_token=token
    )

# ❌ Incorrect - hardcoded credentials
def get_publisher_auth(publisher_domain: str) -> DomoAuth:
    return DomoTokenAuth(
        domo_instance="publisher-instance",
        domo_access_token="hardcoded-token"  # Security risk!
    )
```

### 4. **Store parent_auth During get_by_id() for Automatic Reuse**

When working with published entities, pass `parent_auth` or `parent_auth_retrieval_fn` during `get_by_id()` so it's stored and automatically available for later lineage calls:

```python
# ✅ Correct - parent_auth stored in Publish helper
card = await DomoCard.get_by_id(
    auth=subscriber_auth,
    card_id=card_id,
    check_if_published=True,
    parent_auth_retrieval_fn=get_publisher_auth,
)

# Later: Lineage.get() automatically uses stored parent_auth
lineage = await card.Lineage.get()  # No need to pass auth again!

# ❌ Suboptimal - have to pass auth every time
card = await DomoCard.get_by_id(auth=subscriber_auth, card_id=card_id)
# Now you must pass auth to every lineage/federated call
lineage = await card.Lineage.get(parent_auth_retrieval_fn=get_publisher_auth)
parent = await card.get_federated_parent(parent_auth_retrieval_fn=get_publisher_auth)
```

**Why:** The `parent_auth` is stored in `card.Publish._parent_auth` or `card.Publish._parent_auth_fn` and automatically retrieved by lineage and federated methods, reducing code duplication and potential errors.

### 5. **Cache Subscription Lookups**

Subscription discovery is expensive; cache when possible:

```python
# ✅ Correct - cache subscriptions
class SubscriptionCache:
    def __init__(self, auth):
        self.auth = auth
        self._subscriptions = None
        self._last_refresh = None

    async def get_subscriptions(self, force_refresh=False):
        if self._subscriptions is None or force_refresh:
            domo_everywhere = DomoEverywhere(auth=self.auth)
            self._subscriptions = await domo_everywhere.get_subscriptions()
            self._last_refresh = datetime.now()
        return self._subscriptions

# ❌ Incorrect - repeated API calls
async def get_parent_many_times():
    for i in range(100):
        domo_everywhere = DomoEverywhere(auth=auth)
        await domo_everywhere.get_subscriptions()  # Repeated expensive call
```

### 5. **Use Batch Operations for Multiple Entities**

When working with many federated entities, use concurrent operations:

```python
import asyncio
from domolibrary.utils import chunk_execution as dmce

# ✅ Correct - concurrent requests
async def get_cards_with_publish_info(card_ids: list[str], parent_auth_fn):
    cards = await dmce.gather_with_concurrency(
        *[
            DomoCard.get_by_id(
                auth=auth,
                card_id=cid,
                parent_auth_retrieval_fn=parent_auth_fn,
            )
            for cid in card_ids
        ],
        n=20,  # Limit concurrency
    )

    return [c for c in cards if c.is_federated and c.Federation.is_published]

# ❌ Incorrect - sequential requests
async def get_cards_slow(card_ids: list[str]):
    results = []
    for card_id in card_ids:
        card = await DomoCard.get_by_id(auth=auth, card_id=card_id)
        results.append(card)
    return results
```

### 6. **Handle Lineage Across Boundaries**

Remember that lineage tracking stops at instance boundaries:

```python
# ✅ Correct - explicitly trace across instances using Federation helper
async def full_lineage(dataset_id: str, parent_auth_fn):
    dataset = await DomoDataset.get_by_id(
        auth=auth,
        dataset_id=dataset_id,
        parent_auth_retrieval_fn=parent_auth_fn,
    )

    # Local lineage
    upstream = await dataset.Lineage.get_upstream()

    # Check for federated published sources
    for source in upstream:
        if source.is_federated and source.Federation.is_published:
            publisher_ds = await source.Federation.get_publisher_entity()
            # Now get publisher's lineage
            publisher_upstream = await publisher_ds.Lineage.get_upstream()
            print(f"Publisher has {len(publisher_upstream)} upstream deps")

# ❌ Incorrect - assumes lineage crosses instances automatically
async def broken_lineage(dataset_id):
    dataset = await DomoDataset.get_by_id(auth=auth, dataset_id=dataset_id)
    upstream = await dataset.Lineage.get_upstream()
    # This only gets local upstream; federated sources require explicit traversal
```

---

## Troubleshooting

### Issue 1: "Entity shows as federated but Federation.is_published is False"

**Symptoms:**
```python
card = await DomoCard.get_by_id(auth=auth, card_id="abc123")
print(card.is_federated)  # True
print(card.Federation.is_published)  # False
```

**Cause:** The entity is federated but:
- No `parent_auth_retrieval_fn` was provided to `get_by_id()`
- The entity doesn't have an active subscription
- Subscription discovery failed

**Solution:**
1. Ensure you pass `parent_auth_retrieval_fn`:
   ```python
   card = await DomoCard.get_by_id(
       auth=auth,
       card_id="abc123",
       parent_auth_retrieval_fn=get_parent_auth,  # Required!
   )
   ```

2. Verify subscriptions exist:
   ```python
   domo_everywhere = DomoEverywhere(auth=auth)
   await domo_everywhere.get_subscriptions()
   print(f"Active subscriptions: {len(domo_everywhere.subscriptions)}")
   ```

3. Try manual discovery with increased subscription limit:
   ```python
   await card.Federation.check_if_published(
       retrieve_parent_auth_fn=get_parent_auth,
       entity_type="CARD",
       max_subscriptions_to_check=100,  # Increase limit
   )
   ```

### Issue 2: "Authentication fails when accessing publisher"

**Symptoms:**
```python
publisher = await card.Federation.get_publisher_entity(parent_auth=pub_auth)
# Raises: AuthError or 401 Unauthorized
```

**Cause:** Invalid or expired publisher credentials.

**Solution:**
1. Verify publisher auth works independently:
   ```python
   pub_auth = get_parent_auth(card.Federation.subscription.publisher_domain)
   test_user = await DomoUser.get_by_id(
       auth=pub_auth,
       user_id="some-known-user-id"
   )
   print(f"Publisher auth valid: {test_user is not None}")
   ```

2. Ensure token has sufficient permissions on publisher instance

3. Check token expiration if using temporary credentials

### Issue 3: "Subscription discovery is very slow"

**Symptoms:**
```python
await card.Federation.check_if_published(...)  # Takes 30+ seconds
```

**Cause:** Multiple subscriptions with many publications requiring sequential API calls for each.

**Solution:**
1. Use `max_subscriptions_to_check` to limit the search:
   ```python
   await card.Federation.check_if_published(
       retrieve_parent_auth_fn=get_parent_auth,
       entity_type="CARD",
       max_subscriptions_to_check=10,  # Stop after 10 subscriptions
   )
   ```

2. Implement caching at the application level:
   ```python
   class PublishCache:
       def __init__(self):
           self._results = {}

       async def check_published(self, card, get_auth_fn):
           cache_key = f"{card.auth.domo_instance}:{card.id}"
           if cache_key in self._results:
               return self._results[cache_key]

           result = await card.Federation.check_if_published(
               retrieve_parent_auth_fn=get_auth_fn,
               entity_type="CARD",
           )
           self._results[cache_key] = result
           return result
   ```

### Issue 4: "ValueError: No entity_id available"

**Symptoms:**
```python
federation = FederationContext()
await federation.check_if_published(...)
# Raises: ValueError("No entity_id available - neither _entity_id nor parent is set")
```

**Cause:** Creating a standalone `FederationContext` without providing entity information.

**Solution:**
Use the factory method:
```python
# ✅ Correct - use factory method
federation = FederationContext.from_entity_id(
    auth=auth,
    entity_id="card-123",
    entity_type="CARD",
)

# ✅ Correct - get via entity (automatic)
card = await DomoCard.get_by_id(auth=auth, card_id="card-123")
federation = card.Federation  # Already configured
```

### Issue 5: "Lineage shows incomplete dependencies"

**Symptoms:**
```python
upstream = await dataset.Lineage.get_upstream()
# Returns fewer datasets than expected
```

**Cause:** Lineage API only returns relationships within the instance. Federated sources appear as single entities without their publisher-side lineage.

**Solution:**
Check for federated published sources and trace across instances:
```python
async def complete_upstream(dataset, get_auth_fn):
    local_upstream = await dataset.Lineage.get_upstream()

    all_upstream = []
    for source in local_upstream:
        all_upstream.append(source)

        # Trace federated published sources to publisher
        if source.is_federated and source.Federation.is_published:
            publisher_ds = await source.Federation.get_publisher_entity(
                parent_auth=get_auth_fn(source.Federation.subscription.publisher_domain)
            )

            # Get publisher's upstream
            publisher_upstream = await publisher_ds.Lineage.get_upstream()
            all_upstream.extend(publisher_upstream)

    return all_upstream
```

---

## Summary

**Key Takeaways:**

1. **Single class per entity type**: Use `DomoCard`, `DomoDataset`, etc. - no separate `FederatedDomoCard` classes
2. **Composition pattern**: Federation support via `FederationContext` helper, not inheritance
3. **Property-based detection**: Use `entity.is_federated` property, not `isinstance()`
4. **Federation helper**: Access via `entity.Federation` for subscription/publication operations
5. **Auto-detection**: Pass `parent_auth_retrieval_fn` to `get_by_id()` for automatic publish detection
6. **Explicit auth required**: Cross-instance operations require publisher credentials
7. **Lineage boundaries**: Lineage stops at instance boundaries - trace explicitly

**Quick Reference (Updated Signatures):**

| Task | Method |
|------|--------|
| Get entity | `DomoCard.get_by_id(auth, card_id)` |
| Check if federated | `entity.is_federated` (property) |
| Check if published | `entity.Federation.is_published` (property) |
| Auto-detect published | `get_by_id(..., parent_auth_retrieval_fn=fn)` |
| Discover subscription | `entity.Federation.ensure_subscription(...)` |
| Get publisher entity | `entity.Federation.get_publisher_entity(...)` |
| List subscriptions | `DomoEverywhere.get_subscriptions()` |
| Get publication details | `subscription.get_parent_publication()` |
| Trace lineage (with auto auth) | `entity.Lineage.get()` (uses stored parent_auth if available) |
| Trace lineage (explicit auth) | `entity.Lineage.get(parent_auth=auth, parent_auth_retrieval_fn=fn)` |

**File Locations:**

| Component | Location |
|-----------|----------|
| FederationContext | `classes/subentity/lineage/federation_context.py` |
| PublishResolver | `classes/subentity/lineage/publish_resolver.py` |
| DomoCard | `classes/DomoCard/core.py` |
| DomoDataset | `classes/DomoDataset/core.py` |
| DomoPublication | `classes/DomoEverywhere/core.py` |
| DomoSubscription | `classes/DomoEverywhere/core.py` |

---

*For questions or clarifications, refer to the actual implementations in the `src/domolibrary/` directory.*
