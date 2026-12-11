"""Regression: the owner manager must not assign to a card's read-only `owners` property."""

import asyncio
from types import SimpleNamespace

from domolibrary.classes.DomoCard.manager_owner import DomoCard_OwnerManager


class _Card:
    """Like DomoCard_Default: `owners` is a read-only property."""

    id = "1"
    auth = SimpleNamespace(domo_instance="x")

    def __init__(self):
        self.Access = SimpleNamespace(get_owner_entities=self._owners)

    async def _owners(self, **_):
        return ["u1"]

    @property
    def owners(self):
        return []


def test_get_sets_manager_owners_without_assigning_to_the_card():
    manager = DomoCard_OwnerManager(parent=_Card(), auth=_Card.auth)

    result = asyncio.run(manager.get())

    assert result == ["u1"]
    assert manager.owners == ["u1"]
