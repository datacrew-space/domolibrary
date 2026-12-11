r"""
Test file for DomoCard.Lineage.to_mermaid_diagram() method.

Tests the new generalized federation-aware lineage diagram generation feature.
This method simplifies creating Mermaid diagrams for card lineage, including
federated entities, published entities, and cross-instance scenarios.
"""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoCard.core import DomoCard
from domolibrary.integrations.graphs.mermaid.mermaid_diagram import MermaidDiagram

load_dotenv()

# Setup authentication for tests
token_auth = dmda_token.DomoTokenAuth(
    domo_instance=os.environ["DOMO_INSTANCE"],
    domo_access_token=os.environ["DOMO_ACCESS_TOKEN"],
)

# Test data from environment
TEST_CARD_ID = os.environ.get("CARD_ID_1")


@pytest.mark.asyncio
async def test_to_mermaid_diagram_basic(token_auth=token_auth):
    """Test basic diagram generation from card lineage.

    This test validates that to_mermaid_diagram() generates a valid MermaidDiagram
    with proper structure and formatting.
    """
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    # Generate diagram with defaults (non-federated lineage)
    diagram = await card.Lineage.to_mermaid_diagram()

    # Validate diagram object
    assert diagram is not None
    assert isinstance(diagram, MermaidDiagram)

    # Validate diagram has content
    diagram_str = diagram.to_string()
    assert diagram_str is not None
    assert len(diagram_str) > 0

    # Validate diagram structure (should contain flowchart syntax)
    assert "flowchart" in diagram_str


@pytest.mark.asyncio
async def test_to_mermaid_diagram_with_entity_ids(token_auth=token_auth):
    """Test diagram generation with entity IDs included in labels."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    # Generate diagram with entity IDs
    diagram = await card.Lineage.to_mermaid_diagram(
        include_entity_ids=True,
    )

    assert diagram is not None
    diagram_str = diagram.to_string()

    # Entity IDs should appear in the diagram
    assert str(TEST_CARD_ID) in diagram_str


@pytest.mark.asyncio
async def test_to_mermaid_diagram_direction_lr(token_auth=token_auth):
    """Test diagram generation with left-to-right orientation."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    # Generate diagram with left-right direction
    diagram = await card.Lineage.to_mermaid_diagram(
        direction="LR",
    )

    assert diagram is not None
    diagram_str = diagram.to_string()

    # Should specify left-right orientation
    assert "LR" in diagram_str


@pytest.mark.asyncio
async def test_to_mermaid_diagram_export_to_file(token_auth=token_auth):
    """Test exporting diagram to markdown file."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    # Generate diagram
    diagram = await card.Lineage.to_mermaid_diagram(
        include_entity_ids=True,
    )

    # Create temporary output path
    output_dir = Path(__file__).parent / "test_output"
    output_dir.mkdir(exist_ok=True)
    output_file = output_dir / f"test_diagram_{TEST_CARD_ID}.md"

    try:
        # Export to file
        diagram.export_to_file(
            file_path=output_file,
            title=f"Test Lineage Diagram: {card.title}",
        )

        # Validate file was created
        assert output_file.exists()

        # Validate file has content
        content = output_file.read_text()
        assert len(content) > 0
        assert "flowchart" in content
        assert f"Test Lineage Diagram: {card.title}" in content

    finally:
        # Cleanup
        if output_file.exists():
            output_file.unlink()


@pytest.mark.asyncio
async def test_to_mermaid_diagram_default_parameters(token_auth=token_auth):
    """Test that to_mermaid_diagram() works with all default parameters.

    This test validates the method's usability when called with no arguments
    beyond the auth context (implied by card).
    """
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    # Call with minimal arguments - should use all defaults
    diagram = await card.Lineage.to_mermaid_diagram()

    assert diagram is not None
    diagram_str = diagram.to_string()

    # Verify diagram has reasonable structure
    assert "flowchart" in diagram_str
    assert len(diagram_str) > 50  # Should have substantial content


@pytest.mark.asyncio
async def test_to_mermaid_diagram_parameterization(token_auth=token_auth):
    """Test various parameter combinations for diagram customization."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    # Test different parameter combinations
    test_configs = [
        {"include_federation": True, "include_pages": False},
        {"include_federation": False, "include_pages": True},
        {"include_entity_ids": False, "show_federation_ids": True},
        {"direction": "TB", "include_entity_ids": True},
        {"direction": "LR", "include_entity_ids": True},
    ]

    for config in test_configs:
        diagram = await card.Lineage.to_mermaid_diagram(**config)

        assert diagram is not None
        diagram_str = diagram.to_string()
        assert "flowchart" in diagram_str


@pytest.mark.asyncio
async def test_to_mermaid_diagram_lineage_relationships(token_auth=token_auth):
    """Test that generated diagram includes proper relationships between entities."""
    if not TEST_CARD_ID:
        pytest.skip("CARD_ID_1 not set in environment")

    card = await DomoCard.get_by_id(
        auth=token_auth,
        card_id=TEST_CARD_ID,
    )

    # Generate diagram
    diagram = await card.Lineage.to_mermaid_diagram(
        include_entity_ids=True,
    )

    diagram_str = diagram.to_string()

    # Diagram should contain relationship arrows (Mermaid syntax)
    # Valid relationship operators: -->, --, ===>, etc.
    assert "-->" in diagram_str or "--->" in diagram_str or "==>" in diagram_str


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
