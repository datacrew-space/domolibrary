---
title: Changelog
description: What changed in domolibrary releases, and how to see which version you have installed.
---

# Changelog

## See which version you have

```bash
uv run python -c "import importlib.metadata as m; print(m.version('domolibrary'))"
```

## 5.0.0

A rewrite with breaking changes from 4.x.

- Python 3.13 or newer.
- New package layout: `domolibrary.auth`, `domolibrary.routes`,
  `domolibrary.classes`, `domolibrary.integrations`.
- Module paths, class names and signatures differ from 4.x. There is no
  compatibility layer.
- Logging goes through [crew-logger](https://github.com/datacrew-space/crew-logger).
