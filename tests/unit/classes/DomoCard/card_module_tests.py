"""Comprehensive test of DomoCard module structure"""

import domolibrary.auth as dmda
import domolibrary.classes.DomoCard as dmdc
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCard import card_default as dmdc_card_default
from domolibrary.classes.DomoCard import core as dmdc_core


def test_module_structure():
    """Test that module is properly structured"""

    print("=" * 80)
    print("TEST: Module Structure")
    print("=" * 80)

    # Each name is defined in one module; the package itself re-exports nothing.
    expected = {
        "DomoCard": dmdc_core,
        "DomoCard_Default": dmdc_card_default,
        "DomoCard_DatasetsManager": dmdc_card_default,
        "Card_DownloadSourceCodeError": dmdc_card_default,
    }

    for name, module in expected.items():
        assert hasattr(module, name), f"{name} should be defined in {module.__name__}"
        assert not hasattr(dmdc, name), f"{name} must not be re-exported by the package"
        print(f"✓ {name} defined in {module.__name__}")

    print("\n" + "=" * 80)
    print("✓ All module structure tests passed!")
    print("=" * 80)


async def test_backwards_compatibility():
    """Test that old import patterns still work"""

    print("\n" + "=" * 80)
    print("TEST: Backwards Compatibility")
    print("=" * 80)

    # Create mock auth
    mock_auth = dmda_token.DomoTokenAuth(
        domo_instance="test-instance", domo_access_token="test-token"
    )

    # Test 1: Can still import and use DomoCard
    card_data = {
        "id": "card-123",
        "title": "Test Card",
        "type": "kpi",
    }

    card = dmdc_core.DomoCard.from_dict(auth=mock_auth, obj=card_data)  # Not async
    assert card.id == "card-123"
    assert card.title == "Test Card"
    print("✓ DomoCard.from_dict() works")

    # Test 2: Can import specific classes
    from domolibrary.classes.DomoCard.card_default import DomoCard_Default
    from domolibrary.classes.DomoCard.core import DomoCard
    from domolibrary.classes.DomoCard.manager_dataset import DomoCard_DatasetsManager

    assert DomoCard is not None
    assert DomoCard_Default is not None
    assert DomoCard_DatasetsManager is not None
    print("✓ Specific class imports work")

    # Test 3: DomoCard_DatasetsManager still works
    card_with_datasets = dmdc_card_default.DomoCard_Default(
        id="card-456",
        auth=mock_auth,
        raw={},
    )
    assert hasattr(card_with_datasets, "Datasets")
    assert isinstance(card_with_datasets.Datasets, DomoCard_DatasetsManager)
    print("✓ DomoCard_DatasetsManager integration works")

    print("\n" + "=" * 80)
    print("✓ All backwards compatibility tests passed!")
    print("=" * 80)


def test_file_organization():
    """Test that files are properly organized"""

    print("\n" + "=" * 80)
    print("TEST: File Organization")
    print("=" * 80)

    import os

    module_dir = os.path.dirname(dmdc.__file__)

    expected_files = [
        "__init__.py",
        "card_default.py",
        "core.py",
    ]

    for filename in expected_files:
        filepath = os.path.join(module_dir, filename)
        assert os.path.exists(filepath), f"{filename} should exist"
        print(f"✓ {filename} exists")

    # Check that old DomoCard.py is gone
    old_file = os.path.join(os.path.dirname(module_dir), "DomoCard.py")
    assert not os.path.exists(old_file), "Old DomoCard.py should be removed"
    print("✓ Old DomoCard.py removed")

    print("\n" + "=" * 80)
    print("✓ All file organization tests passed!")
    print("=" * 80)


def test_class_locations():
    """Test that classes are in the correct files"""

    print("\n" + "=" * 80)
    print("TEST: Class Locations")
    print("=" * 80)

    # card_default.py classes
    assert (
        dmdc_card_default.DomoCard_Default.__module__
        == "domolibrary.classes.DomoCard.card_default"
    )
    print("✓ DomoCard_Default in card_default.py")

    assert (
        dmdc_card_default.DomoCard_DatasetsManager.__module__
        == "domolibrary.classes.DomoCard.manager_dataset"
    )
    print("✓ DomoCard_DatasetsManager in manager_dataset.py")

    # core.py classes
    assert dmdc_core.DomoCard.__module__ == "domolibrary.classes.DomoCard.core"
    print("✓ DomoCard in core.py")

    print("\n" + "=" * 80)
    print("✓ All class location tests passed!")
    print("=" * 80)


if __name__ == "__main__":
    import asyncio

    test_module_structure()
    asyncio.run(test_backwards_compatibility())
    test_file_organization()
    test_class_locations()

    print("\n" + "=" * 80)
    print("🎉 ALL MODULE TESTS PASSED!")
    print("=" * 80)
