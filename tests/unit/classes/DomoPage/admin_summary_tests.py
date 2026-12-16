"""A page built from an admin summary loads its cards by ``card_id``."""

from domolibrary.classes.DomoCard import core as card_core
from domolibrary.classes.DomoPage.core import DomoPage


async def test_from_adminsummary_loads_cards_by_card_id(monkeypatch):
    requested = []

    async def fake_get_by_id(*, card_id, **kwargs):
        requested.append(card_id)
        return card_id

    monkeypatch.setattr(card_core.DomoCard, "get_by_id", fake_get_by_id)

    page = await DomoPage._from_adminsummary(
        {"id": "1", "title": "p", "cards": [{"id": 911}, {"id": 912}]},
        auth=None,
    )

    assert requested == [911, 912]
    assert page.cards == [911, 912]
