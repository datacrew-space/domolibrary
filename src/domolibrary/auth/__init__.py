"""Authentication — the entry point of every domolibrary program.

There is no global client in domolibrary: an auth object *is* the client
handle. It carries the three things every call needs — the Domo instance
(`domo_instance`, e.g. ``"mycompany"`` for mycompany.domo.com), the
credential, and a pooled `httpx.AsyncClient` for connection reuse — and
you pass it explicitly as the first argument to every route function and
entity class.

## Pick the class that matches your credential

- `DomoTokenAuth` — access token from *Admin → Authentication → Access
  tokens*. Recommended for scripts and automation (see the
  *Authenticating to Domo* guide for the access-token account pattern).
  Domo docs: [Access Tokens KB](https://www.domo.com/docs/s/article/360042934494).
- `DomoFullAuth` — username + password, for interactive sessions.
- `DomoDeveloperAuth` — OAuth2 client ID + secret from
  developer.domo.com, for the public platform API surface. Domo docs:
  [API Authentication](https://developer.domo.com/portal/1845fc11bbe5d-api-authentication).
- `DomoJupyterFullAuth` / `DomoJupyterTokenAuth` — the same two
  credentials used *inside* Domo's Jupyter Workspaces (both subclass
  `DomoJupyterAuth`).

## The shared contract

Every class inherits from `DomoAuth`, so functions accept `DomoAuth` and
work with any credential type:

- `auth.auth_header` — the header dict `get_data` merges into each
  request (`create_headers` reads this).
- `await auth.get_auth_token()` — retrieve or refresh the token.
- `await auth.who_am_i()` — verify the credential works before doing
  real work; returns the API's user record.
- `await auth.close_session()` — close the pooled httpx session.

Auth classes are dataclasses: construct once, reuse everywhere. Secrets
are `repr=False` fields, so printing an auth object won't leak tokens.

## Session pooling (and how to end it)

On first use, `get_data` caches one pooled `httpx.AsyncClient` on the
auth object and reuses it across calls (controlled by
`RouteContext.reuse_session`, default on) — this amortizes TCP/TLS
handshakes in bulk operations. The pool stays open until you close it;
short-lived scripts can rely on process exit, but long-running apps
should close it explicitly, either with `await auth.close_session()` or
by using the auth as an async context manager:

```python
async with DomoTokenAuth(domo_access_token="...", domo_instance="mycompany") as auth:
    await get_access_tokens(auth)  # reuses one pooled session
# session closed here
```

## Response caching (separate, opt-in)

Response caching is controlled per-call on `RouteContext`
(`cache_responses=True`, optional `cache_config`), not on the auth
object — see `domolibrary.client.context`. Off by default; enable for
read-heavy flows where the same GETs repeat.

It also exports get_secret, the one way to read a secret by name:

    token = get_secret("DOMO_SANDBOX_ACCESS_TOKEN")
    auth = DomoTokenAuth(domo_instance="mycompany", domo_access_token=token)

Type Hinting:
All authentication classes (DomoTokenAuth, DomoFullAuth, DomoDeveloperAuth, etc.)
inherit from DomoAuth and implement the same interface via shared mixins, so
functions can accept `DomoAuth` and work with any auth subclass.
"""

from .base import DomoAuth
from .developer import DomoDeveloperAuth
from .full import DomoFullAuth
from .jupyter import DomoJupyterAuth, DomoJupyterFullAuth, DomoJupyterTokenAuth
from .infisical import (
    InfisicalCliError,
    InfisicalCliNotFoundError,
    InfisicalNotLoggedInError,
    infisical_provider,
)
from .secrets_provider import (
    RecursiveSecretsProviderError,
    SecretNotFoundError,
    SecretsProvider,
    get_secret,
)
from .token import DomoTokenAuth
from .utils import test_is_full_auth, test_is_jupyter_auth

__all__ = [
    "DomoAuth",
    "DomoDeveloperAuth",
    "DomoFullAuth",
    "DomoJupyterAuth",
    "DomoJupyterFullAuth",
    "DomoJupyterTokenAuth",
    "DomoTokenAuth",
    "InfisicalCliError",
    "InfisicalCliNotFoundError",
    "InfisicalNotLoggedInError",
    "RecursiveSecretsProviderError",
    "SecretNotFoundError",
    "SecretsProvider",
    "get_secret",
    "infisical_provider",
    "test_is_full_auth",
    "test_is_jupyter_auth",
]
