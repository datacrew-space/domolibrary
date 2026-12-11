# Integration tests

These call a real Domo instance and are de-selected in CI
(`-m "not integration"`). Set `DOMO_INSTANCE` and `DOMO_ACCESS_TOKEN`, then:

```bash
uv run pytest tests/integration -m integration -v
```

The proofs under `api_semantics/` **create, change and delete objects**. They run
only when `DOMO_SANDBOX_INSTANCE` and `DOMO_SANDBOX_ACCESS_TOKEN` are set. Point
those at a sandbox instance, never at production.
