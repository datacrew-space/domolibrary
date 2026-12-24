"""domolibrary — a Python SDK for the Domo platform APIs.

`domolibrary` gives you programmatic access to the Domo platform: datasets,
cards, pages, dataflows, users, groups, AppDB, Code Engine, Jupyter
Workspaces, and more. It is built on `httpx` and is **async at every I/O
boundary** — API calls are `async` and return structured responses, never
raw `httpx.Response` objects.

## The entry point: an auth object

Everything starts with an authentication object from `domolibrary.auth`. Pick
the class that matches the credential you hold:

| Auth class | Credential | Typical use |
|---|---|---|
| `DomoTokenAuth` | Access token (Admin → Authentication → Access tokens) | Scripts, automation, service accounts |
| `DomoFullAuth` | Username + password | Interactive sessions |
| `DomoDeveloperAuth` | OAuth2 client ID + secret (developer.domo.com) | Public platform API surface |
| `DomoJupyterFullAuth` / `DomoJupyterTokenAuth` | Either of the above, inside Domo | Jupyter Workspaces |

Construct the auth once, then pass it as the first argument to any route
function or entity class:

```python
import asyncio

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.routes.access_token import get_access_tokens


async def main() -> None:
    auth = DomoTokenAuth(
        domo_access_token="...",
        domo_instance="mycompany",  # mycompany.domo.com
    )
    res = await get_access_tokens(auth)
    if res.is_success:
        print(res.response)


asyncio.run(main())
```

Every auth class exposes `await auth.who_am_i()` — call it first to verify
credentials before doing real work.

## How the library is built: the layers

```text
domolibrary.auth      credentials in, auth headers + session pooling out
domolibrary.routes    one module per Domo API endpoint family — the HTTP boundary
domolibrary.classes   curated entity objects (DomoDataset, DomoCard, ...) built on routes
domolibrary.client    the request pipeline: get_data, looper, RouteContext, ResponseGetData
domolibrary.base      shared plumbing: entity registry + the exception hierarchy
```

**Routes map to individual Domo APIs — one function per endpoint
operation, with minimal business logic.** A route function builds the URL,
calls `domolibrary.client.get_data.get_data()`, checks
`ResponseGetData.is_success`, raises a route-level exception on failure,
and returns the API payload essentially as Domo sent it. That thinness is
deliberate: what you read in Domo's API docs (or a browser network trace)
is what the route returns — no hidden transformation to debug.

**Classes are the curated layer.** `domolibrary.classes` wraps the same routes
in friendlier entity objects — `DomoDataset.from_dict()`, collection
managers like `DomoDatasets`, access controllers, PDP helpers — so
application code reads like Domo concepts instead of HTTP calls. Entity
classes delegate to route modules for HTTP rather than calling `get_data`
themselves (the one exception is the `dashboard_builder` helper, which
predates a route wrapper for its endpoints).

## What you can assume from any module

- **Async at I/O boundaries only** — anything that touches the network is
  `async`; pure transforms stay sync.
- **Explicit auth on every call** — no global client state or ambient
  credentials; the `auth` object carries the instance, token, and session
  pool.
- **`ResponseGetData` everywhere** — routes return the same dataclass:
  `status`, `response` (the parsed body), `is_success`, plus
  `request_metadata` and `additional_information` for debugging.
- **Typed, per-module exceptions** — failures raise subclasses of
  `domolibrary.base.exceptions.RouteError` named after the module and HTTP
  method family, e.g. `AccessToken_GET_Error`, `Jupyter_CRUD_Error`.
- **Import from subpackages, not the package root** — e.g.
  `from domolibrary.auth.token import DomoTokenAuth`. The root re-exports only
  `__version__`, `entities`, and `exceptions`.
  Importing it also loads the entity classes that lineage traverses (see
  `domolibrary.classes.lineage_entities`).
- **Session reuse is on by default** — one pooled `httpx.AsyncClient` per
  auth object amortizes TCP/TLS handshakes across calls (opt out with
  `RouteContext(reuse_session=False)`; response *caching* is separate and
  opt-in via `cache_responses=True`).

## Debugging and logging

Every route and `get_data` call accepts a `RouteContext` (or equivalent
keyword arguments) with debugging knobs:

- `debug_api=True` — print and log each request as it fires.
- `dry_run=True` — build the request and return it *without sending*;
  check `ResponseGetData.is_dry_run` before believing a write landed.
- `return_raw=True` — attach the raw `httpx.Response` for inspection.

For structured colored logging, configure once at your entry point with
`domolibrary.utils.logging.set_domolibrary_logger()`, and use the
`is_log_client` / `is_log_route` / `is_log_class` flags on `RouteContext`
to quiet individual layers.

## Exceptions

All errors derive from `domolibrary.base.exceptions.DomoError`, which carries
structured context (`status`, `entity_id`, `domo_instance`,
`additional_context`). `RouteError` additionally holds the failed
`ResponseGetData` as `.res` and pulls the human-readable message out of the
API payload for you. Catch the per-module subclass when you want to handle
one failure mode, or `DomoError` to catch everything the library raises.
"""

import tomllib

# Always read version from pyproject.toml to ensure sync
from importlib import metadata
from pathlib import Path

from .base import entities, exceptions
from .classes import lineage_entities

# Imported only to register its classes, so no name is kept here.
del lineage_entities

pyproject_path = Path(__file__).parent.parent.parent / "pyproject.toml"
try:
    if pyproject_path.exists():
        with open(pyproject_path, "rb") as f:
            pyproject_data = tomllib.load(f)
        __version__ = pyproject_data["project"]["version"]
    else:
        __version__ = metadata.version("domolibrary")
except (
    OSError,
    KeyError,
    tomllib.TOMLDecodeError,
    metadata.PackageNotFoundError,
):
    # Silently fall back to "unknown" if version cannot be determined
    # (async logging not available at module initialization level)
    __version__ = "unknown"

# Define what gets imported with "from domolibrary import *"
__all__ = [
    "__version__",
    "entities",
    "exceptions",
    # "classes",
    # "integrations",
    # "client",
    # "routes",
    # "utils",
]
