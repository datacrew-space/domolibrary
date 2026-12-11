---
title: Stability and versioning
description: How domolibrary numbers its versions, what counts as a breaking change, and what to depend on.
---

# Stability and versioning

Read this page when you want to know how much a domolibrary upgrade can break
your scripts.

- The package classifier says **"Development Status :: 3 - Alpha"**: the library
  is used and maintained, and it is still changing.
- Versions follow semantic versioning. Adding a name is a **minor** bump.
  Removing or renaming a name, changing a signature, changing what a factory
  returns, or changing an entity's `entity_type` is a **major** bump.
- Domo's own APIs are largely undocumented and can change without notice. No
  library version number removes that risk.

## What to depend on

domolibrary has three layers, described in
[How domolibrary is organised](../concepts/how-it-is-organised.md):
`domolibrary.auth`, `domolibrary.routes` and `domolibrary.classes`.

Route functions are the closest to Domo, one API call each. Classes are built on
routes and have a larger surface, so more that can change between versions.
Names that start with an underscore are internal.

## Practical advice

- Read the [Changelog](changelog.md) before any upgrade.
- Pin the version you have tested. With uv, the `uv.lock` file records it.
- After an upgrade, run your script against a test Domo instance before you run
  it against production.
