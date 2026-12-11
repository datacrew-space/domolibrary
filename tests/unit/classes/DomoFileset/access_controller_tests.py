"""`DomoFilesetAccessController.add_owners` was a TRANSFER wearing an add's name.

Three sibling controllers (Card, Page, Dataset) expose an `add_owners` that
really is additive, so the same spelling read as safe on three and destructive
on one. Renamed to `transfer_owner`; `add_owners` stays as a deprecated alias.

Verified live on sandbox-instance 2026-08-31: after the call the fileset's scalar
`owner` had moved to the new user — but `get_fileset_access` listed BOTH
principals as OWNER, so the access list alone makes a transfer look additive.
"""

from __future__ import annotations

import pytest

from domolibrary.classes.DomoFileset.access_controller import (
    DomoFilesetAccessController,
)
from domolibrary.client.response import ResponseGetData
from domolibrary.routes import filesets as fileset_routes


class _Parent:
    def __init__(self):
        self.auth = object()
        self.id = "fs-1"


def _controller():
    return DomoFilesetAccessController.from_parent(_Parent())


@pytest.mark.asyncio
async def test_transfer_owner_calls_the_ownership_transfer_route(monkeypatch):
    calls: list = []

    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(status=200, response={}, is_success=True)

    monkeypatch.setattr(fileset_routes, "transfer_fileset_ownership", fake)

    assert await _controller().transfer_owner(user_id=42) is True
    assert calls[0]["fileset_id"] == "fs-1"
    assert calls[0]["user_id"] == 42


@pytest.mark.asyncio
async def test_add_owners_is_a_deprecated_alias(monkeypatch):
    calls: list = []

    async def fake(**kwargs):
        calls.append(kwargs)
        return ResponseGetData(status=200, response={}, is_success=True)

    monkeypatch.setattr(fileset_routes, "transfer_fileset_ownership", fake)

    with pytest.deprecated_call():
        assert await _controller().add_owners(user_id=42) is True

    assert calls[0]["user_id"] == 42, "the alias must do exactly what it always did"


@pytest.mark.asyncio
async def test_remove_owners_still_has_no_undo():
    """The reason the rename matters: there is no way back."""
    with pytest.raises(NotImplementedError):
        await _controller().remove_owners()
