# HTTP caching

Caching is a cross-cutting concern in the auth and client layer (`client/cached_transport.py`), not
something routes or entity classes implement. Do not add per-method caching in them.

## Behavior

- GET responses are cached per `DomoAuth` instance; the cache is not shared between instances, so
  reuse one auth object.
- Entries expire after a time-to-live (`DEFAULT_TTL` in `cached_transport.py`, overridable per URL
  pattern through the transport's TTL config).
- Paginated collections are cached as one aggregated result.
- POST, PUT and DELETE are never cached. They invalidate by URL pattern: creating a user clears
  `/v1/users/*` reads; updating or deleting one entity clears that entity's path (and dependent
  collections for a delete). Callers do not need to invalidate after their own writes.
- Domo's cache headers are recorded but not used for validation.

## Controlling the cache

On the auth object:

- `auth.cache_stats()` returns `request_cache` and `collection_cache` entries with `total_entries`,
  `hits`, `misses` and `hit_rate`.
- `auth.clear_cache()` drops everything.
- `await auth.invalidate_cache("/v1/users/")` drops entries matching a URL pattern. Prefer this to a
  full clear.
- `auth.set_cache_strategy(strategy)` changes the invalidation strategy (`InvalidationStrategy`,
  default `SMART`).

Use explicit invalidation when a workflow needs guaranteed freshness, for example after another
process wrote to the same instance.

## Troubleshooting

- Every request misses: several `DomoAuth` instances are in use, `clear_cache()` is being called, or
  the URLs differ.
- Stale data after your own update: compare `cache_stats()` before and after; if nothing was
  invalidated, the write went through a different auth instance.
- Memory growth: check `total_entries` and invalidate by pattern.

Related: [Register Pattern](../design_patterns/register-pattern.md)
