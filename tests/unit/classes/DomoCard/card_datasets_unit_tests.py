"""Unit test for DomoCard.Datasets manager (no credentials needed)"""

import domolibrary.auth as dmda
import domolibrary.classes.DomoCard as dmdc
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCard import card_default as dmdc_card_default
from domolibrary.classes.DomoCard import core as dmdc_core


def test_card_datasets_initialization():
    """Test that DomoCard_DatasetsManager is properly initialized"""

    print("=" * 80)
    print("TEST: DomoCard_DatasetsManager Initialization")
    print("=" * 80)

    # Create mock auth
    mock_auth = dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )

    # Create a card manually
    card = dmdc_core.DomoCard(
        id="card-123", auth=mock_auth, title="Test Card", raw={"datasources": []}
    )

    # Verify Datasets property exists
    assert hasattr(card, "Datasets"), "Card should have Datasets property"
    assert card.Datasets is not None, "Datasets should be initialized"
    assert isinstance(card.Datasets, dmdc_card_default.DomoCard_DatasetsManager), (
        "Should be DomoCard_DatasetsManager instance"
    )

    print("✓ Card has Datasets property")
    print(f"✓ Datasets type: {type(card.Datasets).__name__}")
    print(f"✓ Datasets.parent: {card.Datasets.parent.id}")
    print(f"✓ Datasets.auth: {card.Datasets.auth.domo_instance}")

    # Verify parent reference
    assert card.Datasets.parent == card, "Datasets should reference parent card"
    assert card.Datasets.auth == card.auth, "Datasets should use parent auth"

    print("\n" + "=" * 80)
    print("✓ All initialization tests passed!")
    print("=" * 80)


def test_card_datasets_structure():
    """Test DomoCard_DatasetsManager class structure"""

    print("\n" + "=" * 80)
    print("TEST: DomoCard_DatasetsManager Structure")
    print("=" * 80)

    # Verify DomoCard_DatasetsManager has required methods
    assert hasattr(dmdc_card_default.DomoCard_DatasetsManager, "get"), (
        "DomoCard_DatasetsManager should have get method"
    )

    # Verify it's a dataclass
    assert hasattr(
        dmdc_card_default.DomoCard_DatasetsManager, "__dataclass_fields__"
    ), "Should be a dataclass"

    # Check fields
    fields = dmdc_card_default.DomoCard_DatasetsManager.__dataclass_fields__
    assert "parent" in fields, "Should have parent field"
    assert "auth" in fields, "Should have auth field"

    # Verify it inherits from DomoManager
    from domolibrary.base.entities import DomoManager

    assert issubclass(dmdc_card_default.DomoCard_DatasetsManager, DomoManager), (
        "Should inherit from DomoManager"
    )

    print("✓ DomoCard_DatasetsManager has get() method")
    print("✓ DomoCard_DatasetsManager is a dataclass")
    print(f"✓ Fields: {list(fields.keys())}")
    print("✓ DomoCard_DatasetsManager inherits from DomoManager")

    print("\n" + "=" * 80)
    print("✓ All structure tests passed!")
    print("=" * 80)


def test_card_datasets_export():
    """Test that DomoCard_DatasetsManager is exported"""

    print("\n" + "=" * 80)
    print("TEST: DomoCard_DatasetsManager Export")
    print("=" * 80)

    # Verify it's in __all__
    assert "DomoCard_DatasetsManager" in dmdc.__all__, (
        "DomoCard_DatasetsManager should be in __all__"
    )

    # Verify it can be imported
    from domolibrary.classes.DomoCard.card_default import DomoCard_DatasetsManager

    assert DomoCard_DatasetsManager is dmdc_card_default.DomoCard_DatasetsManager

    print("✓ DomoCard_DatasetsManager in __all__")
    print("✓ DomoCard_DatasetsManager can be imported")

    print("\n" + "=" * 80)
    print("✓ All export tests passed!")
    print("=" * 80)


if __name__ == "__main__":
    test_card_datasets_initialization()
    test_card_datasets_structure()
    test_card_datasets_export()

    print("\n" + "=" * 80)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 80)
