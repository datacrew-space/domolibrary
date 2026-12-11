"""Test DomoCard.Datasets manager"""

import os

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
import domolibrary.classes.DomoCard as dmdc
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCard import core as dmdc_core

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ.get("DOMO_INSTANCE", "test-instance"),
    domo_access_token=os.environ.get("DOMO_ACCESS_TOKEN", "test-token"),
)

# Test data from environment
TEST_CARD_ID = os.environ.get("CARD_ID_1")


@pytest.mark.skipif(
    not os.environ.get("DOMO_INSTANCE") or not os.environ.get("CARD_ID_1"),
    reason="Missing DOMO_INSTANCE or CARD_ID_1 in .env file",
)
async def test_card_datasets():
    """Test getting datasets from a card"""

    print("=" * 80)
    print("TEST: DomoCard.Datasets.get()")
    print("=" * 80)

    # Get card
    card = await dmdc_core.DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    print(f"\nCard: {card.title} (ID: {card.id})")
    print(f"Type: {card.type}")

    # Check Datasets property exists
    assert hasattr(card, "Datasets"), "Card should have Datasets property"
    assert card.Datasets is not None, "Datasets should be initialized"

    print(f"\n✓ Datasets property exists: {type(card.Datasets).__name__}")

    # Get datasets
    print("\nFetching datasets...")
    datasets = await card.Datasets.get()

    print(f"Found {len(datasets)} dataset(s)")

    for i, dataset in enumerate(datasets, 1):
        print(f"\nDataset {i}:")
        print(f"  ID: {dataset.id}")
        print(f"  Name: {dataset.name}")
        print(f"  Type: {type(dataset).__name__}")

        # Verify it's a DomoDataset instance
        from domolibrary.classes.DomoDataset.core import DomoDataset

        assert isinstance(dataset, DomoDataset), "Should return DomoDataset instances"

    # Verify parent's datasets field was updated
    assert card.datasets == datasets, "Parent datasets field should be updated"

    print("\n" + "=" * 80)
    print("✓ All tests passed!")
    print("=" * 80)


@pytest.mark.skipif(
    not os.environ.get("DOMO_INSTANCE") or not os.environ.get("CARD_ID_1"),
    reason="Missing DOMO_INSTANCE or CARD_ID_1 in .env file",
)
async def test_card_without_datasets():
    """Test card that might not have datasets"""

    print("\n" + "=" * 80)
    print("TEST: Card without datasets")
    print("=" * 80)

    # Create a mock card (you may need to use a real card ID that has no datasets)
    card = await dmdc_core.DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,  # Replace with card without datasets if needed
    )

    # Even if no datasets, should return empty list
    datasets = await card.Datasets.get()

    print(f"Datasets: {len(datasets)}")
    assert isinstance(datasets, list), "Should return list even if empty"

    print("✓ Handled gracefully")


if __name__ == "__main__":
    import asyncio

    asyncio.run(test_card_datasets())
    # asyncio.run(test_card_without_datasets())
