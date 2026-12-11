---
title: Changelog
description: What changed in domolibrary releases, and how to see which version you have installed.
---

# Changelog

## See which version you have

```bash
uv run python -c "import importlib.metadata as m; print(m.version('domolibrary'))"
```

## 6.0.0 (unreleased)

Breaking changes.

- The `timeout` parameter is now `timeout_seconds` everywhere it appeared:
  `get_data`, `get_data_stream`, `looper`, the dataset query, instance switcher
  and publish routes, and the matching class methods. The value, its unit
  (seconds) and the defaults are unchanged.
- Search your scripts for `timeout=` before you upgrade. `get_data` and most
  route functions accept extra keyword arguments, so an old `timeout=` can be
  ignored without an error, and the default timeout then applies.
- Best-effort lookups (beast mode formulas, lineage and publish resolution,
  the Jupyter folder upload, the Magic ETL docs fallback, the workflow
  validator and bulk role assignment) now skip only the errors they expect,
  mostly `DomoError`, and log them. Any other error now reaches your code.
- A publisher auth function with the documented signature
  `fn(publisher_domain)` is now called correctly. `context` is passed only to a
  function that accepts it.
- The library no longer catches `Exception` anywhere. `run_with_retry` without
  `errors_to_retry_tp` retries only `DomoError` and `httpx.HTTPError`.
  `ScriptAnalysisError` now wraps only `SyntaxError` and `ValueError`; any
  other error from the analyzer graph reaches your code unwrapped.
- `domolibrary.utils.logging.get_stdlib_logger` is removed. A failed log flush
  is reported on stderr.
- Deprecated aliases and compatibility shims are removed. Use the replacement:
  - `domolibrary.routes.card.update_card_owners` -> `replace_card_owners`.
  - `domolibrary.routes.card.update_card_pages` -> `replace_card_pages`.
  - `domolibrary.routes.enterprise_apps.get_design_permissions` ->
    `get_design_owners`.
  - `DomoFilesetAccessController.add_owners` -> `transfer_owner`. It transfers
    ownership; it never added an owner.
  - `InstanceSwitcher_Mapping.from_obj` -> `from_dict`.
  - `DomoJupyter_Content.schedule_dataflow` -> `update_dataflow`.
  - `DomoWorkflow_Definition.layouts` -> `data_list`.
  - `DomoDataflow_Definition.gui` -> `Canvas.to_dict()`.
  - `DomoCard.datasets` always returned an empty list. Use
    `await card.Datasets.get()` and read `card.Datasets.datasets`.
- Unused parameters are removed:
  `DomoGroup.create_from_name(is_include_manage_groups_role=...)`,
  `get_company_domains(handle_err_fn=...)` and
  `get_colored_logger(force=...)`.
  `env_auth_resolver` renames its unused second parameter to `_bearer_token`.
- Removed with no replacement because they were stubs or had no caller:
  `DomoRelationshipManager.get_entity_relationships` (returned `None`),
  `DomoDataset_Schema._test_missing_columns` and the private helpers
  `DomoEntity._initialize_schedule_from_raw`, `DomoCard_Default._check_if_published`,
  `MagicETL_Dataflow._is_magic_etl`, `DomoGroup._from_grouplist_json` and
  `DomoJupyter_Account._from_account`.

## 5.0.0

A rewrite with breaking changes from 4.x.

- Python 3.13 or newer.
- New package layout: `domolibrary.auth`, `domolibrary.routes`,
  `domolibrary.classes`, `domolibrary.integrations`.
- Module paths, class names and signatures differ from 4.x. There is no
  compatibility layer.
- Logging goes through [crew-logger](https://github.com/datacrew-space/crew-logger).
