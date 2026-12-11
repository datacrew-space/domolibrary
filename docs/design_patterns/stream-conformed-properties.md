# Stream conformed properties

Stream configurations name the same concept differently per data provider (Snowflake `query`,
Athena High Bandwidth `enteredCustomQuery`, Snowflake Internal Unload `customQuery`). A conformed
property is a semantic name that `DomoStream` resolves to the right provider attribute, so callers
write `stream.sql` instead of branching on `data_provider_key`.

## How it resolves

1. `ConformedProperty` (name, description, provider-to-attribute `mappings`) lives in
   `src/domolibrary/classes/DomoDataset/stream_configs/_conformed.py`; every instance is registered
   in the `CONFORMED_PROPERTIES` dict there.
2. Each conformed property is a `@property` on `DomoStream` that calls
   `_get_conformed_value(<registry key>)`.
3. That looks up the registry entry, finds the attribute mapped for the stream's provider, and reads
   it from `typed_config`.
4. A provider with no mapping returns `None`. `stream.sql` on a Google Sheets stream is `None`, and
   `stream.spreadsheet` is set. Check for `None` instead of testing the provider.

The registry and the `DomoStream` properties are the list of what exists. Read them, not a copy.
Property name and registry key can differ: `stream.sql` tries `"query"`, then `"custom_query"`.
`stream.dataset_id` is the exception that always returns a `str`.

`typed_config` stays available for provider-specific access; conformed properties are additive.

## Adding one

Add a `ConformedProperty` entry to `CONFORMED_PROPERTIES`, then add the matching `@property` on
`DomoStream` that calls `_get_conformed_value`. List every provider key whose config exposes the
concept. Cover it in the DomoDataset stream tests.

## Related

- [Register Pattern](./register-pattern.md)
- [Subentity Pattern](./subentity-pattern.md)
