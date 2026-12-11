"""Shared auth for the API-semantics proofs.

Everything under `tests/integration/` is auto-marked `integration` by the root
conftest and de-selected in CI (`-m "not integration"`), so these hit a real
Domo instance only when someone runs them deliberately:

    uv run pytest tests/integration/api_semantics -m integration -v

The proofs create, change and delete objects, so they read their own variables
(`DOMO_SANDBOX_INSTANCE`, `DOMO_SANDBOX_ACCESS_TOKEN`) and skip without them.
"""

from __future__ import annotations

import os

import pytest

from domolibrary.auth.token import DomoTokenAuth


@pytest.fixture(scope="session")
def sandbox_auth():
    """DomoTokenAuth for a sandbox instance that tests may mutate."""
    instance = os.environ.get("DOMO_SANDBOX_INSTANCE")
    token = os.environ.get("DOMO_SANDBOX_ACCESS_TOKEN")
    if not instance or not token:
        pytest.skip("DOMO_SANDBOX_INSTANCE and DOMO_SANDBOX_ACCESS_TOKEN not set")
    return DomoTokenAuth(domo_instance=instance, domo_access_token=token)
