# Federated and published entities

The decisions are in
[ADR 0002](../adr/0002-published-and-federated-content.md). API behaviour
described here is observed, unverified elsewhere.

## Two different things

- **Published** content was delivered by a publication through a subscription.
  The publisher is another Domo instance.
- A **federated** dataset reads data that lives in another instance, without
  publish.

Both kinds of dataset have the type `domo-federateddata`, so the type string
cannot separate them. The transport type can.

## Origin

`entity.origin` is one of `Origin.LOCAL`, `PUBLISHED`, `FEDERATED` or `UNKNOWN`.

| Entity | How it is decided |
|---|---|
| Dataset | Transport type `PUBLISH` is `PUBLISHED`, `FEDERATED` is `FEDERATED`, any other is `LOCAL`, none is `UNKNOWN` |
| Card, page, app | No marker of their own: `UNKNOWN` until a match proves `PUBLISHED` |

`card.reads_published_data` reports whether a card's datasources are delivered
ones. That, and a locked page, are evidence only. A text card has no datasource.

## Tracing lineage to the publisher

Domo's lineage API stops at the instance edge. To go on, the library reads the
subscription (which names the publisher and publication), then the publisher's
association rows, so it needs auth for the publisher:

```python
from domolibrary.classes.DomoDataset.core import DomoDataset


async def trace(subscriber_auth, publisher_auth, dataset_id):
    dataset = await DomoDataset.get_by_id(
        auth=subscriber_auth, dataset_id=dataset_id
    )
    links = await dataset.Lineage.get(parent_auth=publisher_auth)

    if not dataset.Lineage.is_complete:
        for gap in dataset.Lineage.gaps:
            print(gap.reason, gap.entity_type, gap.entity_id, gap.detail)

    return links
```

Pass `parent_auth_retrieval_fn` instead of `parent_auth` when the publisher is
not known in advance. It is called with the publisher's domain and may be async.

A trace does not raise for what it cannot follow. It lists it in
`Lineage.gaps` (no subscription, no match, ambiguous match, unmodeled type,
refused request and more; see `GapReason`) and logs a warning. Check
`is_complete` before treating the result as the whole lineage.

## Matching

The association rows form the manifest: everything a publication delivers,
including cards on pages and their datasets.

```python
publication = await subscription.get_parent_publication(parent_auth=publisher_auth)
manifest = await publication.get_manifest(subscription.subscriber_domain)
match = await publication.match_publisher(entity, subscription.subscriber_domain)

match.publisher_id  # None when no match is proven
match.method  # "domo_id" or "name"
match.candidates
```

Domo's object ID decides when the rows carry it. The `subscriberObjectId` was
empty on every row observed, so the usual method is the name (datasets) or title
(cards, pages, apps), among items of the same type in that manifest. Several
candidates, or a candidate whose name could not be read, is no match.

A match by name can be wrong if the publisher renamed an item after delivering
it, or if a local object has the same title as a published one. Check
`match.method` where that matters.

## Subscriptions

A subscription summary carries counts, not object IDs:
`subscription.status`, `subscription.content_counts` and
`await subscription.get_manifest(parent_auth=publisher_auth)`. The counts need
not equal the publisher's own.

## Publication lineage

`publication.Lineage.get()` returns the published items themselves, each with
its upstream beneath it. A content type the library does not model appears as a
gap.

## Not modeled

Warehouse federation as distinct from Domo-to-Domo federation.
