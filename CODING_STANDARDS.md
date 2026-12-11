# domolibrary coding standards

Judgement calls a reviewer applies to a diff. Anything a tool can check lives in `pyproject.toml` (ruff)
and `tests/unit/`, not here. Terms are in [`GLOSSARY.md`](GLOSSARY.md).

## Public API

The import surface of domolibrary is a contract. Adding a name is minor. Removing or renaming a
name, changing a signature, changing what a factory returns, or changing an entity's `entity_type` (dispatch routes on
it) is a **major** bump; flag a diff that does one of these without saying so in the PR.

## Claims about Domo carry a proof

Domo's API is undocumented and not guessable. Any statement in a docstring, comment, guide or ADR about how a Domo
endpoint behaves cites one test in `tests/integration/api_semantics/` by path. A claim with no test says so where it
is made (*"rests on the endpoint shape, not verified"*).

A proof is **reversible**: snapshot, mutate, assert, restore in a `finally`, then assert the restore. It mutates only
an entity it created, or uses Domo's `?temporary=true` flag.

## Layers

- A route returns a `ResponseGetData` or a plain payload, never an entity: building entities is the class layer's job.
- An integration that writes in several steps states what a mid-way failure leaves behind (rollback, or a documented
  partial state), because Domo has no transactions.
- HTTP response caching belongs to the client transport (`src/domolibrary/client/cached_transport.py`). A cache added in a
  route or class needs a stated reason and an invalidation path.
- Async only at I/O; pure transforms are sync.
- Library code receives credentials as a `DomoAuth`, never unpacked. A secret's value never reaches a log, an exception
  message or a `repr`; its name may.

## Errors

- Bad input raises a plain `ValueError` or `TypeError`; the boundary types in the GLOSSARY are for failures past
  validation.
- A lookup that fails raises. Returning `None` on an unsuccessful response hides the failure from the caller.
- A class catches a route error only to run a deliberate alternate strategy, and never relabels a Domo failure as
  `ClassError`.
- A new exception subclass earns its place only when some caller needs to branch on it, and its name says what went
  wrong.

## Entities and Subentities

- Concrete `DomoEntity` subclasses register themselves at import time. When dispatch misses a type, import its
  module; a second registry or a fallback map is a defect.
- Name a class by the GLOSSARY test (Manager, Subentity, Instance setting, Relationship controller).
- A sub-domain with its own lifecycle, typed children or computed properties becomes a Subentity built with
  `from_parent`; plain scalars stay on the entity.
- Each piece of data has one owning Subentity. Siblings do not reach into each other; cross-Subentity joins go on the
  parent, typed as a `Protocol` when the concrete import would be circular.
- Delegating shorthands on the root go one level deep and never copy the Subentity's API.
- Subentities write to Domo only through an explicit `update()`, so a property setter stays local.
- Federation, access and lineage are composed helpers (`.Federation`, access controllers, `Lineage`), not subclasses.

## Typed elements

- Domo payloads become typed objects at the boundary: `from_dict` to read, a named factory (`create()`,
  `from_action()`) to build, `to_dict` to send. Call sites use the typed element instead of a hand-built dict.
- Use an enum for a fixed set of API-defined values and the register pattern when new types arrive with their own
  behaviour. Normalise enum-or-string once at the function boundary (`utils.enums.normalize_enum`), not at each use.

## Logging

DEBUG for API detail (routes and class methods); INFO for decisions in integration logic. Messages carry the entity
id. How to call the logger is in [`docs/usage_guides/logging.md`](docs/usage_guides/logging.md).

## MCP server

A destructive workflow tool defaults to `dry_run=True`.

## Tests

Tests exercise the public interface and assert on behaviour, not on call counts or private state. Integration tests
clean up what they create. When a module is touched, remove its `>>>` docstring examples in the same change.

## Mechanical rules with no check yet

These are mechanical, so they belong in a check; until one lands, existing code has violations and a reviewer applies
them to new code only.

- Layer order is `auth`, `client`, `routes`, `classes`, `integrations`; a module imports only from layers below it.
  `classes/` and `integrations/` reach Domo through `routes/`, never their own `httpx.AsyncClient`.
- A route function carries `@gd.route_function` then `@log_call`, and takes `auth`, its domain arguments, then
  keyword-only `context: RouteContext | None = None` and `**context_kwargs`, passed to `get_data` unchanged.
- Code outside `src/domolibrary/auth/secrets_provider.py` reads a secret with `get_secret`, not `load_dotenv`
  or `os.environ`.
- MCP tools register through `build_server()` and the registries, not `@mcp.tool`.
- `Sub.from_dict(d).to_dict() == d` for every registered subtype.
