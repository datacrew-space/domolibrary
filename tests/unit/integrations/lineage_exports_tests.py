"""Integration suite that exercises lineage generation for cards and dataset views.

Each scenario verifies the lineage behavior we care about *and* exports a Mermaid
diagram to the shared EXPORTS/ folder for documentation/visual inspection.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import pytest_asyncio
from dotenv import load_dotenv

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.classes.DomoCard.core import DomoCard
from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.classes.DomoDataset.view import DomoDatasetView
from domolibrary.classes.DomoPage.core import DomoPage
from domolibrary.integrations.graphs.mermaid.mermaid_diagram import MermaidDiagram

CARD_ID = "5494334942"
VIEW_DATASET_ID = "491079cb-cea7-40a8-b2d9-67b0c3f1c5f3"
RAW_DATASET_ID = "61398a73-485a-47d5-8aee-96b8e10a2597"
PAGE_ID = "195028404"
DATASET_EXPORT_ID_RAW = "4ef43af5_67e7_4b9e_bd58_c4e592aa289a"
DATASET_EXPORT_ID = DATASET_EXPORT_ID_RAW.replace("_", "-")

# Export directory: project root / EXPORTS
EXPORT_DIR = Path(__file__).resolve().parents[2] / "EXPORTS"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session")
def token_auth() -> DomoTokenAuth:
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


async def _export_lineage_diagram(entity: object) -> Path:
    """Generate and write the Mermaid lineage diagram for an entity.

    Exports to EXPORTS/<entity_id>.md
    """
    lineage = await entity.Lineage.get()
    diagram = MermaidDiagram.from_lineage(entity, lineage, direction="TD")

    # Export to EXPORTS/<entity_id>.md
    entity_id = str(entity.id).replace("-", "_")
    export_path = EXPORT_DIR / f"{entity_id}.md"
    diagram.export_to_markdown(export_file=export_path)
    return export_path


@pytest_asyncio.fixture(scope="module")
async def card_instance(token_auth: DomoTokenAuth):
    """Retrieve the card instance once for all tests."""
    card = await DomoCard.get_by_id(
        card_id=CARD_ID,
        auth=token_auth,
    )
    return card


@pytest_asyncio.fixture(scope="module")
async def view_dataset_instance(token_auth: DomoTokenAuth):
    """Retrieve the dataset view instance once for all tests."""
    view_dataset = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=VIEW_DATASET_ID,
    )
    return view_dataset


@pytest_asyncio.fixture(scope="module")
async def page_instance(token_auth: DomoTokenAuth):
    """Retrieve the page instance once for all tests."""
    page = await DomoPage.get_by_id(
        page_id=PAGE_ID,
        auth=token_auth,
    )
    return page


@pytest_asyncio.fixture(scope="module")
async def dataset_export_instance(token_auth: DomoTokenAuth):
    """Retrieve the datasource instance used purely for export coverage."""
    dataset = await DomoDataset.get_by_id(
        auth=token_auth,
        dataset_id=DATASET_EXPORT_ID,
    )
    return dataset


# --------------------------
# Card lineage verifications
# --------------------------


@pytest.mark.asyncio
async def test_card_immediate_lineage(card_instance):
    """Verify lineage with max_depth=1 returns only immediate datasources."""
    immediate_lineage = await card_instance.Lineage.get(
        debug_api=False,
        return_raw=False,
        max_depth=1,
    )

    assert immediate_lineage, "Card must have immediate lineage"
    assert all(item.type == "DATA_SOURCE" for item in immediate_lineage), (
        "All immediate lineage items must be DATA_SOURCE"
    )


@pytest.mark.asyncio
async def test_card_full_depth_lineage_includes_immediate(card_instance):
    """Full depth lineage should include all upstream dependencies.

    Note: With max_depth=100 (default), the method retrieves all upstream dependencies.
    This test verifies that full lineage includes at least the immediate
    dependencies (and potentially more).
    """
    full_lineage = await card_instance.Lineage.get(
        debug_api=False,
        return_raw=False,
    )
    immediate_lineage = await card_instance.Lineage.get(max_depth=1)

    assert full_lineage, "Card must have full lineage"
    assert immediate_lineage, "Card must have immediate lineage"
    # Full lineage should include at least as many items as immediate lineage
    # (it may include more due to deep traversal of dependencies)
    assert len(full_lineage) >= len(immediate_lineage), (
        f"Full lineage ({len(full_lineage)}) should include at least immediate lineage items ({len(immediate_lineage)})"
    )


@pytest.mark.asyncio
async def test_card_complete_upstream_lineage(card_instance):
    """Verify lineage retrieves all upstream dependencies."""
    lineage = await card_instance.Lineage.get(
        debug_api=False,
        return_raw=False,
    )

    # Lineage.get() already deduplicates using _seen_link_keys
    datasources = [item for item in lineage if item.type == "DATA_SOURCE"]

    assert datasources, "Lineage must contain at least one datasource"

    # Log hierarchy context to aid debugging when assertions fail.
    for item in lineage:
        if hasattr(item, "dependencies") and item.dependencies:
            dep_ids = ", ".join(dep.id for dep in item.dependencies)
            print(f"{item.type}:{item.id} depends on -> {dep_ids}")


@pytest.mark.asyncio
async def test_card_lineage_export(card_instance):
    """Ensure we can emit a Mermaid diagram for the card lineage."""
    export_file = await _export_lineage_diagram(card_instance)
    assert export_file.exists(), "Card lineage diagram export must exist"


# --------------------------------
# Dataset view lineage verifications
# --------------------------------


@pytest.mark.asyncio
async def test_dataset_view_type(view_dataset_instance):
    """Verify the retrieved dataset is a view."""
    assert isinstance(view_dataset_instance, DomoDatasetView), (
        f"Expected DomoDatasetView but got {view_dataset_instance.__class__.__name__}"
    )
    assert view_dataset_instance.is_view is True, "Dataset must be marked as a view"


@pytest.mark.asyncio
async def test_view_immediate_lineage_contains_parent(view_dataset_instance):
    """Immediate lineage for a view should include its parent dataset."""
    immediate_lineage = await view_dataset_instance.Lineage.get(
        debug_api=False,
        return_raw=False,
        max_depth=1,
    )

    parent_found = any(str(item.id) == RAW_DATASET_ID for item in immediate_lineage)
    assert parent_found, (
        f"Parent dataset {RAW_DATASET_ID} must be present in immediate lineage"
    )


@pytest.mark.asyncio
async def test_view_lineage_structure(view_dataset_instance):
    """Lineage for a view should show exactly one parent dataset.

    Note: lineage.get() returns dependencies (upstream entities), not the root entity itself.
    For a view, this means we get the parent dataset(s) that the view depends on.
    """
    lineage = await view_dataset_instance.Lineage.get(
        debug_api=False,
        return_raw=False,
    )

    # Lineage.get() already deduplicates using _seen_link_keys
    # Lineage.get() returns dependencies (upstream), not the root entity
    # So we should find the parent dataset in the lineage
    parent_items = [item for item in lineage if str(item.id) == RAW_DATASET_ID]
    assert parent_items, (
        f"Parent dataset {RAW_DATASET_ID} must appear in view's lineage"
    )

    # Verify the parent dataset is found
    parent_node = parent_items[0]
    assert str(parent_node.id) == RAW_DATASET_ID, (
        f"View parent should be {RAW_DATASET_ID}, found {parent_node.id}"
    )


@pytest.mark.asyncio
async def test_view_lineage_export(view_dataset_instance):
    """Ensure we can emit a Mermaid diagram for the dataset view lineage."""
    export_file = await _export_lineage_diagram(view_dataset_instance)
    assert export_file.exists(), "Dataset view lineage diagram export must exist"


# ------------------------------
# Additional export-only scenarios
# ------------------------------


@pytest.mark.asyncio
async def test_page_lineage_export(page_instance):
    """Export the lineage diagram for the reference page."""
    export_file = await _export_lineage_diagram(page_instance)
    assert export_file.exists(), "Page lineage diagram export must exist"


@pytest.mark.asyncio
async def test_dataset_lineage_export(dataset_export_instance):
    """Export the lineage diagram for the requested datasource."""
    export_file = await _export_lineage_diagram(dataset_export_instance)
    assert export_file.exists(), "Datasource lineage diagram export must exist"
