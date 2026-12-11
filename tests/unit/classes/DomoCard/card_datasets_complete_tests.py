"""Test DomoCard_DatasetsManager.get() method works correctly"""

import domolibrary.auth as dmda
import domolibrary.classes.DomoCard as dmdc
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCard import card_default as dmdc_card_default
from domolibrary.classes.DomoCard import core as dmdc_core


def test_card_datasets_get_caching():
    """Test that datasets are cached in the manager"""

    print("=" * 80)
    print("TEST: DomoCard_DatasetsManager Caching")
    print("=" * 80)

    # Create mock auth
    mock_auth = dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )

    # Create a card
    card = dmdc_core.DomoCard(
        id="card-123", auth=mock_auth, title="Test Card", raw={"datasources": []}
    )

    # Verify datasets property returns from manager
    assert hasattr(card, "datasets"), "Card should have datasets property"
    assert card.datasets == [], "Should return empty list initially"

    # Verify manager has datasets field
    assert hasattr(card.Datasets, "datasets"), "Manager should have datasets field"
    assert card.Datasets.datasets == [], "Manager datasets should be empty initially"

    print("✓ Card.datasets property works")
    print("✓ DomoCard_DatasetsManager.datasets field exists")
    print("✓ Both return empty list initially")

    # Simulate adding datasets to manager
    mock_dataset = type("MockDataset", (), {"id": "ds-1", "name": "Test Dataset"})()
    card.Datasets.datasets = [mock_dataset]

    # Verify card.datasets reflects the change
    assert len(card.datasets) == 1, "Should have 1 dataset"
    assert card.datasets[0].id == "ds-1", "Should be the mock dataset"

    print("✓ Manager datasets can be set")
    print("✓ Card.datasets property reflects manager datasets")

    print("\n" + "=" * 80)
    print("✓ All caching tests passed!")
    print("=" * 80)


def test_cardmanager_fields():
    """Test that DomoCard_DatasetsManager has all required fields"""

    print("\n" + "=" * 80)
    print("TEST: DomoCard_DatasetsManager Fields")
    print("=" * 80)

    # Check dataclass fields
    fields = dmdc_card_default.DomoCard_DatasetsManager.__dataclass_fields__

    required_fields = ["parent", "auth", "datasets"]
    for field_name in required_fields:
        assert field_name in fields, f"Should have {field_name} field"
        print(f"✓ Has {field_name} field")

    # Check repr settings
    assert not fields["parent"].repr, "parent should have repr=False"
    assert not fields["auth"].repr, "auth should have repr=False"
    assert not fields["datasets"].repr, "datasets should have repr=False"

    print("✓ All fields have repr=False")

    print("\n" + "=" * 80)
    print("✓ All field tests passed!")
    print("=" * 80)


if __name__ == "__main__":
    test_card_datasets_get_caching()
    test_cardmanager_fields()

    print("\n" + "=" * 80)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 80)
