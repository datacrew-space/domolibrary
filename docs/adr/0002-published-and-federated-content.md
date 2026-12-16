# 2. Publish, federation and lineage tracing

## Context

Observed, unverified elsewhere: one publisher/subscriber pair, plus the
federated datasets on the publisher.

| Subject | Behaviour |
|---|---|
| Published dataset (subscriber side) | `transportType` `PUBLISH`, type `domo-federateddata`, no `cloudId`, stream with empty configuration |
| Federated dataset | `transportType` `FEDERATED`, the same type `domo-federateddata`, usually a `cloudId` |
| Card | No marker of its own. Its datasources carry the type. A text card has no datasource |
| Page | No `isFederated`. The one page delivered by publish was `locked` |
| App Studio app | No marker seen |
| Subscription | Publisher domain, publication ID, counts per content type, status. No publisher object IDs |
| `GET .../publish/v2/subscription/{id}` | 405. The summaries list works |
| Publication `children` | Top-level items only, including types such as `ORG_TEMPLATE` |
| Publisher association rows | The expanded manifest (cards, app views, forms and more). `subscriberObjectId` empty on every row |
| Domo lineage API | Stops at the instance edge |

The type string therefore cannot separate publish from federation, and nothing
Domo returned links a subscriber object to its publisher object.

## Decision

1. **Origin replaces `is_federated`.** `origin` is `LOCAL`, `PUBLISHED`,
   `FEDERATED` or `UNKNOWN`. Datasets decide from transport type. Cards, pages
   and apps have no marker, so they are `UNKNOWN` until a match proves them
   `PUBLISHED`; `reads_published_data` reports what their datasources say. A
   locked page is evidence only, never a decision.
2. **Trace from the subscriber.** Subscription summaries give the publisher and
   publication; the publisher's association rows give the manifest.
3. **Matching says how it matched.** Domo's object ID when the rows carry it,
   otherwise the name, searched only within that publication's manifest and only
   among items of the same type. Several candidates means no match, never a
   guess.
4. **Lineage says when it is incomplete.** Anything skipped (no subscription, no
   match, ambiguous match, unmodeled type, refused request) is listed on the
   lineage and logged. It does not raise.
5. **Publication lineage lists the published items**, each with its upstream
   beneath it.

## Consequences

- Breaking: `is_federated` is gone.
- A name match can be wrong if a publisher renamed an item after it was
  delivered. Callers can see that the match was by name.
- Not modelled: warehouse federation as distinct from Domo-to-Domo federation.
