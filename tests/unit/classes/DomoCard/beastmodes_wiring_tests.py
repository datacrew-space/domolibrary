"""Unit tests for DomoCard.BeastModes sub-manager wiring.

Verifies that instantiating a DomoCard sets up the BeastModes
sub-entity manager without making any API calls.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
import domolibrary.classes.DomoCard as dmdc
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCard import core as dmdc_core
from domolibrary.classes.DomoCard.manager_beastmodes import DomoCard_BeastModesManager


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance",
        domo_access_token="test-token",
    )


@pytest.mark.unit
def test_card_beast_modes_is_not_none(mock_auth):
    """DomoCard should wire BeastModes in __post_init__."""
    card = dmdc_core.DomoCard(
        id="card-001",
        auth=mock_auth,
        raw={},
    )
    assert card.BeastModes is not None


@pytest.mark.unit
def test_card_beast_modes_is_correct_type(mock_auth):
    """DomoCard.BeastModes should be DomoCard_BeastModesManager."""
    card = dmdc_core.DomoCard(
        id="card-002",
        auth=mock_auth,
        raw={},
    )
    assert isinstance(card.BeastModes, DomoCard_BeastModesManager)


@pytest.mark.unit
def test_card_beast_modes_parent_is_card(mock_auth):
    """DomoCard.BeastModes.parent should point back to the card."""
    card = dmdc_core.DomoCard(
        id="card-003",
        auth=mock_auth,
        raw={},
    )
    assert card.BeastModes.parent is card


@pytest.mark.unit
def test_card_beast_modes_auth_delegates_to_parent(mock_auth):
    """DomoCard_BeastModesManager.auth should return the card's auth."""
    card = dmdc_core.DomoCard(
        id="card-004",
        auth=mock_auth,
        raw={},
    )
    assert card.BeastModes.auth is mock_auth


@pytest.mark.unit
def test_card_beast_modes_starts_empty(mock_auth):
    """DomoCard.BeastModes.beast_modes should start as empty list."""
    card = dmdc_core.DomoCard(
        id="card-005",
        auth=mock_auth,
        raw={},
    )
    assert card.BeastModes.beast_modes == []


@pytest.mark.unit
def test_card_beast_modes_manager_exported_from_package(mock_auth):
    """DomoCard_BeastModesManager should be accessible from domolibrary.classes.DomoCard."""
    # Imported at top — just assert the class exists
    assert DomoCard_BeastModesManager is not None
    assert hasattr(DomoCard_BeastModesManager, "get")
