"""Auth resolvers for the domolibrary MCP server.

`env_auth_resolver` is the default standalone resolver: a single Domo instance
configured via `DOMO_INSTANCE` / `DOMO_ACCESS_TOKEN`. Multi-tenant deployments
inject their own resolver (caller token -> stored per-instance credential).
"""

from __future__ import annotations

import os

from ..auth.token import DomoTokenAuth


async def env_auth_resolver(
    instance: str, _bearer_token: str | None = None
) -> DomoTokenAuth:
    """Resolve auth from environment for a single standalone Domo instance.

    The `instance` argument is accepted for interface parity with multi-tenant
    resolvers but standalone mode always uses the env-configured instance.
    """
    domo_instance = os.environ.get("DOMO_INSTANCE")
    access_token = os.environ.get("DOMO_ACCESS_TOKEN")
    if not domo_instance or not access_token:
        raise RuntimeError(
            "DOMO_INSTANCE and DOMO_ACCESS_TOKEN must be set for the standalone "
            "domolibrary MCP server (env_auth_resolver)."
        )
    return DomoTokenAuth(domo_access_token=access_token, domo_instance=domo_instance)
