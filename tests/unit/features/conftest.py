"""Shared fixtures for feature-level integration tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from domolibrary.auth.token import DomoTokenAuth


@pytest.fixture(scope="session")
def token_auth():
    """Provide authentication for integration tests, failing fast if creds are missing."""

    env_file = Path(__file__).resolve().parents[2] / ".env"
    if env_file.exists():
        load_dotenv(env_file)

    domo_instance = os.getenv("DOMO_INSTANCE")
    domo_access_token = os.getenv("DOMO_ACCESS_TOKEN")

    if not domo_instance or not domo_access_token:
        pytest.fail(
            "DOMO_INSTANCE and DOMO_ACCESS_TOKEN must be configured in the environment"
        )

    return DomoTokenAuth(
        domo_instance=domo_instance,
        domo_access_token=domo_access_token,
    )
