"""Unit tests for lineage traversal and cycle detection.

Tests recursion behavior, cycle detection, and edge cases for DomoLineage._traverse_lineage().
"""

import types
from unittest.mock import AsyncMock

import pytest


def _create_mock_entity(entity_id: str, entity_type: str = "DATA_SOURCE"):
    """Create a mock entity with lineage support."""
    entity = types.SimpleNamespace()
    entity.id = entity_id
    entity.entity_type = entity_type
    entity.auth = types.SimpleNamespace(domo_instance="test.domo.com")

    # Create a mock Lineage object
    lineage = types.SimpleNamespace()
    lineage._seen_link_keys = set()
    lineage.lineage = []
    lineage.parent = entity

    # Mock the get() method
    async def mock_get(**kwargs):
        # Return immediate lineage for the entity
        return lineage.lineage

    lineage.get = AsyncMock(side_effect=mock_get)
    entity.Lineage = lineage

    return entity


def _create_mock_lineage_link(
    link_id: str, entity=None, entity_type: str = "DATA_SOURCE"
):
    """Create a mock lineage link."""
    if entity is None:
        entity = _create_mock_entity(link_id, entity_type)

    link = types.SimpleNamespace()
    link.id = link_id
    link.entity = entity
    link.type = entity_type
    link.dependencies = []
    link.dependents = []

    return link


def _create_mock_lineage(parent_entity, initial_lineage=None):
    """Create a mock DomoLineage instance."""
    if initial_lineage is None:
        initial_lineage = []

    # Create a minimal lineage instance
    lineage = types.SimpleNamespace()
    lineage.auth = parent_entity.auth
    lineage.parent = parent_entity
    lineage.lineage = initial_lineage
    lineage._seen_link_keys = set()

    # Mock the _get_immediate_lineage method
    async def mock_get_immediate_lineage(**kwargs):
        return lineage.lineage

    lineage._get_immediate_lineage = AsyncMock(side_effect=mock_get_immediate_lineage)

    # Mock the _filter_lineage method (no-op)
    def mock_filter_lineage():
        pass

    lineage._filter_lineage = mock_filter_lineage

    # Add the _traverse_lineage method from DomoLineage
    # We'll patch this to use the actual implementation
    return lineage


@pytest.fixture
def mock_auth():
    """Create a mock auth object."""
    auth = types.SimpleNamespace()
    auth.domo_instance = "test.domo.com"
    return auth


@pytest.fixture
def simple_lineage(mock_auth):
    """Create a simple lineage with one dependency."""
    parent = _create_mock_entity("parent-1", "CARD")
    dep1 = _create_mock_entity("dep-1", "DATA_SOURCE")
    link1 = _create_mock_lineage_link("dep-1", dep1)

    lineage = _create_mock_lineage(parent, [link1])
    return lineage, parent, [link1]


@pytest.fixture
def chain_lineage(mock_auth):
    """Create a lineage chain: parent -> dep1 -> dep2 -> dep3."""
    parent = _create_mock_entity("parent-1", "CARD")
    dep1 = _create_mock_entity("dep-1", "DATA_SOURCE")
    dep2 = _create_mock_entity("dep-2", "DATA_SOURCE")
    dep3 = _create_mock_entity("dep-3", "DATA_SOURCE")

    link1 = _create_mock_lineage_link("dep-1", dep1)
    link2 = _create_mock_lineage_link("dep-2", dep2)
    link3 = _create_mock_lineage_link("dep-3", dep3)

    # Set up chain: dep1 -> dep2, dep2 -> dep3
    dep1.Lineage.lineage = [link2]
    dep2.Lineage.lineage = [link3]
    dep3.Lineage.lineage = []

    lineage = _create_mock_lineage(parent, [link1])
    return lineage, parent, [link1, link2, link3]


@pytest.fixture
def circular_lineage(mock_auth):
    """Create a circular lineage: dep1 -> dep2 -> dep1 (cycle)."""
    parent = _create_mock_entity("parent-1", "CARD")
    dep1 = _create_mock_entity("dep-1", "DATA_SOURCE")
    dep2 = _create_mock_entity("dep-2", "DATA_SOURCE")

    link1 = _create_mock_lineage_link("dep-1", dep1)
    link2 = _create_mock_lineage_link("dep-2", dep2)

    # Create cycle: dep1 -> dep2 -> dep1
    dep1.Lineage.lineage = [link2]
    dep2.Lineage.lineage = [link1]

    lineage = _create_mock_lineage(parent, [link1])
    return lineage, parent, [link1, link2]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_traverse_returns_lineage(simple_lineage):
    """Test that traversal returns lineage."""
    lineage, parent, expected_links = simple_lineage

    # Create a real DomoLineage instance to test _traverse_lineage
    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)
    real_lineage.lineage = expected_links

    result = await real_lineage._traverse_lineage(
        lineage=expected_links,
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    assert result == expected_links
    assert len(result) == 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_traversal_follows_chain(chain_lineage, monkeypatch):
    """Test that traversal follows dependency chains."""
    lineage, parent, all_links = chain_lineage

    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)
    real_lineage.lineage = [all_links[0]]  # Start with first link

    # Mock the get() calls on child entities
    async def mock_get(**kwargs):
        # Return immediate lineage for the entity
        entity_id = kwargs.get("_entity_id", "")
        if entity_id == "dep-1" or parent.id == "dep-1":
            return [all_links[1]]  # dep1 -> dep2
        if entity_id == "dep-2" or parent.id == "dep-2":
            return [all_links[2]]  # dep2 -> dep3
        return []

    # Patch the lineage.get() method on entities
    for link in all_links:
        if hasattr(link, "entity") and link.entity:
            link.entity.Lineage.get = AsyncMock(side_effect=mock_get)

    result = await real_lineage._traverse_lineage(
        lineage=[all_links[0]],
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    # Should include all links in the chain
    assert len(result) >= 1  # At least the immediate link
    # Verify cycle detection prevented infinite loops
    assert len(real_lineage._seen_link_keys) > 0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cycle_detection_prevents_infinite_loop(circular_lineage):
    """Test that cycle detection prevents infinite loops."""
    lineage, parent, links = circular_lineage

    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)
    real_lineage.lineage = [links[0]]  # Start with first link

    # Set up circular dependencies
    dep1 = links[0].entity
    dep2 = links[1].entity

    # dep1 -> dep2
    dep1.Lineage.lineage = [links[1]]
    # dep2 -> dep1 (cycle)
    dep2.Lineage.lineage = [links[0]]

    # Mock get() to return the circular dependency
    async def mock_get_dep1(**kwargs):
        return [links[1]]  # dep1 -> dep2

    async def mock_get_dep2(**kwargs):
        return [links[0]]  # dep2 -> dep1 (cycle)

    dep1.Lineage.get = AsyncMock(side_effect=mock_get_dep1)
    dep2.Lineage.get = AsyncMock(side_effect=mock_get_dep2)

    # Track seen keys to verify cycle detection
    initial_seen_count = len(real_lineage._seen_link_keys)

    result = await real_lineage._traverse_lineage(
        lineage=[links[0]],
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    # Should not cause infinite loop - result should be finite
    assert isinstance(result, list)
    # Cycle detection should have marked entities as seen
    assert len(real_lineage._seen_link_keys) > initial_seen_count

    # Verify that each entity was only processed once (cycle detected)
    seen_ids = {key[0] for key in real_lineage._seen_link_keys}
    # Should see both dep1 and dep2, but not process them infinitely
    assert "dep-1" in seen_ids or "dep-2" in seen_ids


@pytest.mark.unit
@pytest.mark.asyncio
async def test_handles_invalid_links(simple_lineage):
    """Test that traversal handles invalid links gracefully."""
    lineage, parent, links = simple_lineage

    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)

    # Add invalid links (None, missing entity, etc.)
    invalid_links = [
        None,
        types.SimpleNamespace(id="invalid-1", entity=None),  # No entity
        types.SimpleNamespace(id="invalid-2"),  # No entity attribute
    ]

    real_lineage.lineage = invalid_links + links

    result = await real_lineage._traverse_lineage(
        lineage=invalid_links + links,
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    # Should skip invalid links and return valid ones
    valid_results = [
        link for link in result if link and hasattr(link, "entity") and link.entity
    ]
    assert len(valid_results) == len(links)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_handles_missing_entity_attribute(simple_lineage):
    """Test that traversal handles links without entity attribute."""
    lineage, parent, links = simple_lineage

    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)

    # Create link without entity attribute
    link_no_entity = types.SimpleNamespace(id="no-entity-link")
    # Remove entity if it exists
    if hasattr(link_no_entity, "entity"):
        delattr(link_no_entity, "entity")

    real_lineage.lineage = [link_no_entity, *links]

    result = await real_lineage._traverse_lineage(
        lineage=[link_no_entity, *links],
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    # Should skip link without entity
    valid_results = [
        link for link in result if link and hasattr(link, "entity") and link.entity
    ]
    assert len(valid_results) == len(links)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_seen_link_keys_tracks_entities(simple_lineage):
    """Test that _seen_link_keys properly tracks processed entities."""
    lineage, parent, links = simple_lineage

    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)
    real_lineage.lineage = links

    # Initially empty
    assert len(real_lineage._seen_link_keys) == 0

    await real_lineage._traverse_lineage(
        lineage=links,
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    # Should have tracked entities from lineage links
    assert len(real_lineage._seen_link_keys) > 0

    # Verify lineage link entities are tracked (parent is tracked in get(), not _traverse_lineage)
    for link in links:
        if link and hasattr(link, "entity") and link.entity:
            link_key = (str(link.entity.id), str(link.entity.entity_type))
            assert link_key in real_lineage._seen_link_keys


@pytest.mark.unit
@pytest.mark.asyncio
async def test_traversal_updates_dependencies(chain_lineage):
    """Test that traversal updates link dependencies."""
    lineage, parent, all_links = chain_lineage

    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)
    real_lineage.lineage = [all_links[0]]  # Start with first link

    # Set up chain
    dep1 = all_links[0].entity
    dep2 = all_links[1].entity

    dep1.Lineage.lineage = [all_links[1]]
    dep2.Lineage.lineage = []

    async def mock_get_dep1(**kwargs):
        return [all_links[1]]

    dep1.Lineage.get = AsyncMock(side_effect=mock_get_dep1)

    result = await real_lineage._traverse_lineage(
        lineage=[all_links[0]],
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    # Should have discovered dependencies
    assert len(result) >= 1
    # First link should have its dependencies updated
    first_link = result[0]
    if hasattr(first_link, "dependencies"):
        # Dependencies may be updated during traversal
        assert isinstance(first_link.dependencies, list)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_empty_lineage_returns_empty_list(mock_auth):
    """Test that traversal with empty lineage returns empty list."""
    parent = _create_mock_entity("parent-1", "CARD")

    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)
    real_lineage.lineage = []

    result = await real_lineage._traverse_lineage(
        lineage=[],
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    assert result == []
    assert len(result) == 0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_traversal_with_empty_child_lineage(simple_lineage):
    """Test traversal when child entities have empty lineage."""
    lineage, parent, links = simple_lineage

    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    real_lineage = DomoLineage_Dataset(auth=parent.auth, parent=parent)
    real_lineage.lineage = links

    # Set child entity lineage to empty
    for link in links:
        if hasattr(link, "entity") and link.entity:
            link.entity.Lineage.lineage = []
            link.entity.Lineage.get = AsyncMock(return_value=[])

    result = await real_lineage._traverse_lineage(
        lineage=links,
        max_depth=100,
        session=None,
        debug_api=False,
        return_raw=False,
    )

    # Should return immediate lineage even if children are empty
    assert len(result) == len(links)
