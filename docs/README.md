# domolibrary docs

Long-lived documentation for domolibrary. The mkdocs site is built from
`apidocs/`, not from this directory.

## Layout

- `domo_concepts/`: non-obvious Domo behavior ([index](domo_concepts/README.md)).
- `usage_guides/`: [HTTP caching](usage_guides/http-caching.md) and
  [logging](usage_guides/logging.md).
- `design_patterns/`: durable architecture patterns, such as the
  [register pattern](design_patterns/register-pattern.md),
  [Subentity](design_patterns/subentity-pattern.md) and
  [stream conformed properties](design_patterns/stream-conformed-properties.md).

One doc per topic. When two docs overlap, merge them and update this index in the
same change.
