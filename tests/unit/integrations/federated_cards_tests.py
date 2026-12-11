"""Test federated and published card classes using composition pattern"""

import domolibrary.auth as dmda
import domolibrary.classes.DomoCard as dmdc
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCard import card_default as dmdc_card_default
from domolibrary.classes.DomoCard import core as dmdc_core
from domolibrary.classes.subentity.lineage.federation_context import FederationContext


async def test_card_factory():
    """Test that DomoCard.from_dict uses composition for federated cards"""

    print("=" * 80)
    print("TEST: Card Factory Pattern with Composition")
    print("=" * 80)

    # Create mock auth
    mock_auth = dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )

    # Test 1: Regular card
    regular_card_data = {
        "id": "card-123",
        "title": "Regular Card",
        "type": "kpi",
        "isFederated": False,
    }

    card = dmdc_core.DomoCard.from_dict(auth=mock_auth, obj=regular_card_data)
    assert isinstance(card, dmdc_core.DomoCard), "Regular card should be DomoCard"
    assert card.id == "card-123"
    assert card.title == "Regular Card"
    assert not card.is_federated, "Regular card should not be federated"
    # Federation helper is initialized for all cards but only used for federated ones
    assert card.Federation is not None, "Federation helper initialized in __post_init__"
    print(f"✓ Regular card: {type(card).__name__}")

    # Test 2: Federated card uses composition
    federated_card_data = {
        "id": "card-456",
        "title": "Federated Card",
        "type": "kpi",
        "isFederated": True,
    }

    fed_card = dmdc_core.DomoCard.from_dict(auth=mock_auth, obj=federated_card_data)
    assert isinstance(fed_card, dmdc_core.DomoCard), "Federated card should be DomoCard"
    assert fed_card.id == "card-456"
    assert fed_card.title == "Federated Card"
    assert fed_card.is_federated, "Card should be marked as federated"
    assert fed_card.Federation is not None, (
        "Federated card should have Federation helper"
    )
    assert isinstance(fed_card.Federation, FederationContext), (
        "Federation helper should be FederationContext"
    )
    print(
        f"✓ Federated card uses composition: {type(fed_card).__name__} with .Federation"
    )

    # Test 3: Check _is_federated method
    assert not dmdc_core.DomoCard._is_federated(regular_card_data)
    assert dmdc_core.DomoCard._is_federated(federated_card_data)
    print("✓ _is_federated() method works correctly")

    print("\n" + "=" * 80)
    print("✓ All factory tests passed!")
    print("=" * 80)


def test_card_composition():
    """Test composition pattern for federated cards"""

    print("\n" + "=" * 80)
    print("TEST: Card Composition Pattern")
    print("=" * 80)

    from domolibrary.base.entities import DomoEntity_w_Lineage

    # Check DomoCard_Default
    assert issubclass(dmdc_card_default.DomoCard_Default, DomoEntity_w_Lineage), (
        "DomoCard_Default should inherit from DomoEntity_w_Lineage"
    )
    print("✓ DomoCard_Default inherits from DomoEntity_w_Lineage")

    # Check DomoCard factory
    assert issubclass(dmdc_core.DomoCard, dmdc_card_default.DomoCard_Default), (
        "DomoCard should inherit from DomoCard_Default"
    )
    print("✓ DomoCard inherits from DomoCard_Default")

    # Check that DomoCard instances support federation via composition
    assert hasattr(dmdc_core.DomoCard, "enable_federation_support"), (
        "DomoCard should have enable_federation_support method (from base class)"
    )
    print("✓ DomoCard supports federation via composition")

    print("\n" + "=" * 80)
    print("✓ All composition tests passed!")
    print("=" * 80)


def test_card_exports():
    """Test that the package re-exports nothing"""

    print("\n" + "=" * 80)
    print("TEST: Card Exports")
    print("=" * 80)

    expected_exports = [
        "DomoCard_Default",
        "DomoCard",
        "DomoCard_DatasetsManager",
        "Card_DownloadSourceCodeError",
    ]

    for export in expected_exports:
        assert not hasattr(dmdc, export), f"{export} must not be re-exported"
        print(f"✓ {export} not re-exported by the package")

    print("\n" + "=" * 80)
    print("✓ All export tests passed!")
    print("=" * 80)


if __name__ == "__main__":
    import asyncio

    asyncio.run(test_card_factory())
    test_card_composition()
    test_card_exports()

    print("\n" + "=" * 80)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 80)
