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

## 5.0.0

A rewrite with breaking changes from 4.x.

- Python 3.13 or newer.
- New package layout: `domolibrary.auth`, `domolibrary.routes`,
  `domolibrary.classes`, `domolibrary.integrations`.
- Module paths, class names and signatures differ from 4.x. There is no
  compatibility layer.
- Logging goes through [crew-logger](https://github.com/datacrew-space/crew-logger).
