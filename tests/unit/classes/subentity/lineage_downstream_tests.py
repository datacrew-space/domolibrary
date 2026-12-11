"""Unit tests for downstream lineage features.

Tests get_datacenter_lineage(traverse_down), get_downstream(), get_impact(),
DomoLineage_Card._get_immediate_dependents(), DomoLineage_Page.get_downstream(),
and to_dict() with downstream data.
"""

from __future__ import annotations

import types
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Sentinel for "explicitly None entity" (distinct from default-None param)
# ---------------------------------------------------------------------------
_EXPLICIT_NONE = object()


# ---------------------------------------------------------------------------
# Helpers – lightweight mock objects that satisfy the code under test
# ---------------------------------------------------------------------------


def _make_mock_auth():
    """Create a mock auth object."""
    auth = types.SimpleNamespace()
    auth.domo_instance = "test.domo.com"
    return auth


def _make_mock_entity(entity_id: str, entity_type: str = "DATA_SOURCE"):
    """Create a mock entity with lineage support."""
    entity = types.SimpleNamespace()
    entity.id = entity_id
    entity.entity_type = entity_type
    entity.auth = _make_mock_auth()
    return entity


def _make_mock_link(
    link_id: str,
    entity_type: str = "DATA_SOURCE",
    entity=_EXPLICIT_NONE,
    dependencies=None,
    dependents=None,
):
    """Create a mock DomoLineage_Link-like object.

    Uses the real DomoLineage_Link subclass registered for the given
    entity_type so that .type, .id, .dependencies, .dependents behave
    correctly.

    Pass entity=_EXPLICIT_NONE (default) to auto-create a mock entity.
    Pass entity=None to create a link with entity=None (e.g. fetch failed).
    """
    from domolibrary.classes.subentity.lineage.lineage_link import (
        _get_lineage_link_class,
    )

    if entity is _EXPLICIT_NONE:
        entity = _make_mock_entity(link_id, entity_type)

    link_cls = _get_lineage_link_class(entity_type)
    return link_cls(
        auth=_make_mock_auth(),
        id=link_id,
        entity=entity,
        _type=entity_type,
        dependencies=dependencies or [],
        dependents=dependents or [],
    )


def _make_dataset_lineage_instance(parent_entity=None):
    """Create a DomoLineage_Dataset instance for testing.

    Uses DomoLineage_Dataset so that parent_type resolves correctly
    through the lineage type registry.
    """
    from domolibrary.classes.DomoDataset.lineage import DomoLineage_Dataset

    if parent_entity is None:
        parent_entity = _make_mock_entity("ds-1", "DATA_SOURCE")

    # Register a mock class name for the parent so parent_type works
    from domolibrary.classes.subentity.lineage.base import _LINEAGE_TYPE_REGISTRY

    class_name = parent_entity.__class__.__name__
    if class_name not in _LINEAGE_TYPE_REGISTRY:
        _LINEAGE_TYPE_REGISTRY[class_name] = parent_entity.entity_type

    return DomoLineage_Dataset(auth=parent_entity.auth, parent=parent_entity)


def _make_lineage_instance(parent_entity=None):
    """Create a DomoLineage_Dataset instance for testing.

    This is the same as _make_dataset_lineage_instance but named for
    general use. Uses DomoLineage_Dataset because the base DomoLineage
    class requires parent_type to resolve through the registry.
    """
    return _make_dataset_lineage_instance(parent_entity)


# ---------------------------------------------------------------------------
# 1. get_datacenter_lineage() with traverse_down parameter
# ---------------------------------------------------------------------------


class TestGetDatacenterLineageTraverseDown:
    """Tests for get_datacenter_lineage() traverse_down parameter."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_traverse_down_true_passes_traverse_down_true(self):
        """Verify traverseDown=true is passed when traverse_down=True."""
        lineage = _make_lineage_instance()

        mock_response = MagicMock()
        mock_response.response = {}

        with patch(
            "domolibrary.classes.subentity.lineage.base.datacenter_routes.get_lineage_upstream",
            new_callable=AsyncMock,
            return_value=mock_response,
        ) as mock_api:
            await lineage.get_datacenter_lineage(
                traverse_down=True,
                traverse_up=False,
                populate_self=False,
            )

            mock_api.assert_called_once()
            call_kwargs = mock_api.call_args
            assert call_kwargs.kwargs.get("traverse_down") is True

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_default_traverse_down_is_false(self):
        """Verify default traverse_down=False passes traverseDown=false."""
        lineage = _make_lineage_instance()

        mock_response = MagicMock()
        mock_response.response = {}

        with patch(
            "domolibrary.classes.subentity.lineage.base.datacenter_routes.get_lineage_upstream",
            new_callable=AsyncMock,
            return_value=mock_response,
        ) as mock_api:
            await lineage.get_datacenter_lineage(
                populate_self=False,
            )

            mock_api.assert_called_once()
            call_kwargs = mock_api.call_args
            assert call_kwargs.kwargs.get("traverse_down") is False

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_traverse_down_and_up_both_true(self):
        """Verify both traverse_up and traverse_down can be True simultaneously."""
        lineage = _make_lineage_instance()

        mock_response = MagicMock()
        mock_response.response = {}

        with patch(
            "domolibrary.classes.subentity.lineage.base.datacenter_routes.get_lineage_upstream",
            new_callable=AsyncMock,
            return_value=mock_response,
        ) as mock_api:
            await lineage.get_datacenter_lineage(
                traverse_up=True,
                traverse_down=True,
                populate_self=False,
            )

            mock_api.assert_called_once()
            call_kwargs = mock_api.call_args
            assert call_kwargs.kwargs.get("traverse_up") is True
            assert call_kwargs.kwargs.get("traverse_down") is True

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_max_depth_passed_to_api(self):
        """Verify max_depth is passed through to the datacenter API."""
        lineage = _make_lineage_instance()

        mock_response = MagicMock()
        mock_response.response = {}

        with patch(
            "domolibrary.classes.subentity.lineage.base.datacenter_routes.get_lineage_upstream",
            new_callable=AsyncMock,
            return_value=mock_response,
        ) as mock_api:
            await lineage.get_datacenter_lineage(
                max_depth=3,
                traverse_down=True,
                populate_self=False,
            )

            mock_api.assert_called_once()
            call_kwargs = mock_api.call_args
            assert call_kwargs.kwargs.get("max_depth") == 3

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_populate_self_true_sets_lineage(self):
        """Verify populate_self=True (default) sets self.lineage."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        link1 = _make_mock_link("ds-2", "DATA_SOURCE")

        # Use patch.object to mock get_datacenter_lineage at a level that
        # lets us test the populate_self behavior directly.
        # We patch the datacenter route AND the entity loading.
        mock_response = MagicMock()
        mock_response.response = {
            "ds-2": {
                "id": "ds-2",
                "type": "DATA_SOURCE",
                "parents": [],
                "children": [],
            },
        }

        with (
            patch(
                "domolibrary.classes.subentity.lineage.base.datacenter_routes.get_lineage_upstream",
                new_callable=AsyncMock,
                return_value=mock_response,
            ),
            patch(
                "domolibrary.classes.subentity.lineage.base.DomoLineage_Link.from_dict",
                return_value=link1,
            ),
            patch.object(
                link1,
                "get_entity",
                new_callable=AsyncMock,
                return_value=None,
            ),
        ):
            # Clear lineage first
            lineage.lineage = []
            result = await lineage.get_datacenter_lineage(populate_self=True)

            # self.lineage should be set to the result
            assert lineage.lineage is not None
            assert len(lineage.lineage) > 0
            assert lineage.lineage == result

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_populate_self_false_does_not_set_lineage(self):
        """Verify populate_self=False does NOT set self.lineage."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Pre-set lineage to a known value
        upstream_link = _make_mock_link("upstream-ds-1", "DATA_SOURCE")
        lineage.lineage = [upstream_link]

        link1 = _make_mock_link("ds-2", "DATA_SOURCE")

        mock_response = MagicMock()
        mock_response.response = {
            "ds-2": {
                "id": "ds-2",
                "type": "DATA_SOURCE",
                "parents": [],
                "children": [],
            },
        }

        with (
            patch(
                "domolibrary.classes.subentity.lineage.base.datacenter_routes.get_lineage_upstream",
                new_callable=AsyncMock,
                return_value=mock_response,
            ),
            patch(
                "domolibrary.classes.subentity.lineage.base.DomoLineage_Link.from_dict",
                return_value=link1,
            ),
            patch.object(
                link1,
                "get_entity",
                new_callable=AsyncMock,
                return_value=None,
            ),
        ):
            result = await lineage.get_datacenter_lineage(populate_self=False)

            # self.lineage should NOT have been overwritten
            assert len(lineage.lineage) == 1
            assert lineage.lineage[0].id == "upstream-ds-1"
            # But the result should still contain the fetched links
            assert len(result) > 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_populate_self_default_is_true(self):
        """Verify backward compatibility: default params produce same behavior as before.

        Without explicitly passing populate_self, it should default to True
        and set self.lineage.
        """
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        link1 = _make_mock_link("ds-2", "DATA_SOURCE")

        mock_response = MagicMock()
        mock_response.response = {
            "ds-2": {
                "id": "ds-2",
                "type": "DATA_SOURCE",
                "parents": [],
                "children": [],
            },
        }

        with (
            patch(
                "domolibrary.classes.subentity.lineage.base.datacenter_routes.get_lineage_upstream",
                new_callable=AsyncMock,
                return_value=mock_response,
            ),
            patch(
                "domolibrary.classes.subentity.lineage.base.DomoLineage_Link.from_dict",
                return_value=link1,
            ),
            patch.object(
                link1,
                "get_entity",
                new_callable=AsyncMock,
                return_value=None,
            ),
        ):
            # Call WITHOUT populate_self — should default to True
            lineage.lineage = []
            result = await lineage.get_datacenter_lineage()

            # self.lineage should be set (backward compatible)
            assert lineage.lineage is not None
            assert len(lineage.lineage) > 0
            assert lineage.lineage == result


# ---------------------------------------------------------------------------
# 2. get_downstream() method
# ---------------------------------------------------------------------------


class TestGetDownstream:
    """Tests for the get_downstream() method."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_downstream_lineage_populated(self):
        """Verify downstream_lineage is populated after get_downstream()."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Create mock downstream links
        card_link = _make_mock_link("card-1", "CARD")
        page_link = _make_mock_link("page-1", "PAGE")
        root_link = _make_mock_link(
            "ds-1",
            "DATA_SOURCE",
            entity=parent,
            dependents=[card_link, page_link],
        )

        downstream_result = [root_link, card_link, page_link]

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=downstream_result,
        ):
            result = await lineage.get_downstream()

            assert len(lineage.downstream_lineage) == 3
            assert result == lineage.downstream_lineage

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_immediate_dependents_populated_from_root(self):
        """Verify immediate_dependents is populated from root link's dependents."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        card_link = _make_mock_link("card-1", "CARD")
        page_link = _make_mock_link("page-1", "PAGE")
        root_link = _make_mock_link(
            "ds-1",
            "DATA_SOURCE",
            entity=parent,
            dependents=[card_link, page_link],
        )

        downstream_result = [root_link, card_link, page_link]

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=downstream_result,
        ):
            await lineage.get_downstream()

            assert len(lineage.immediate_dependents) == 2
            assert lineage.immediate_dependents[0].id == "card-1"
            assert lineage.immediate_dependents[1].id == "page-1"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_lineage_not_overwritten(self):
        """Verify self.lineage is NOT overwritten by get_downstream().

        This is the critical bug fix: get_downstream() must use
        populate_self=False so that upstream lineage is preserved.
        """
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Pre-populate upstream lineage
        upstream_link = _make_mock_link("upstream-ds-1", "DATA_SOURCE")
        lineage.lineage = [upstream_link]

        # Create downstream result
        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=[root_link],
        ) as mock_gdl:
            await lineage.get_downstream()

            # Verify get_datacenter_lineage was called with populate_self=False
            call_kwargs = mock_gdl.call_args
            assert call_kwargs.kwargs.get("populate_self") is False

        # Verify upstream lineage is preserved
        assert len(lineage.lineage) == 1
        assert lineage.lineage[0].id == "upstream-ds-1"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_max_depth_passed_through(self):
        """Verify max_depth is passed through to get_datacenter_lineage."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=[root_link],
        ) as mock_gdl:
            await lineage.get_downstream(max_depth=5)

            call_kwargs = mock_gdl.call_args
            assert call_kwargs.kwargs.get("max_depth") == 5

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_downstream_calls_with_traverse_down_true(self):
        """Verify get_downstream calls get_datacenter_lineage with traverse_down=True."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=[root_link],
        ) as mock_gdl:
            await lineage.get_downstream()

            call_kwargs = mock_gdl.call_args
            assert call_kwargs.kwargs.get("traverse_down") is True
            assert call_kwargs.kwargs.get("traverse_up") is False

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_no_root_link_means_empty_immediate_dependents(self):
        """Verify that if root link is not found, immediate_dependents stays empty."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Return links that don't include the root entity
        other_link = _make_mock_link("other-1", "CARD")

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=[other_link],
        ):
            await lineage.get_downstream()

            assert lineage.immediate_dependents == []

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_default_max_depth_is_one(self):
        """Verify default max_depth=1 for safety (popular datasets may have 1000+ dependents)."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=[root_link],
        ) as mock_gdl:
            await lineage.get_downstream()

            call_kwargs = mock_gdl.call_args
            assert call_kwargs.kwargs.get("max_depth") == 1

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_downstream_lineage_not_aliased_with_lineage(self):
        """Verify downstream_lineage and lineage are NOT the same object (no aliasing).

        This is critical: if downstream_lineage is the same list object as lineage,
        mutations to one would affect the other.
        """
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Pre-populate upstream lineage
        upstream_link = _make_mock_link("upstream-ds-1", "DATA_SOURCE")
        lineage.lineage = [upstream_link]

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])
        card_link = _make_mock_link("card-1", "CARD")

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=[root_link, card_link],
        ):
            await lineage.get_downstream()

            # downstream_lineage must not be the same object as lineage
            assert lineage.downstream_lineage is not lineage.lineage
            # Verify they have different contents
            assert any(node.id == "upstream-ds-1" for node in lineage.lineage)
            assert not any(
                node.id == "upstream-ds-1" for node in lineage.downstream_lineage
            )

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_empty_downstream_returns_empty_list(self):
        """Verify empty downstream returns empty list."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=[],
        ):
            result = await lineage.get_downstream()

            assert result == []
            assert lineage.downstream_lineage == []
            assert lineage.immediate_dependents == []


# ---------------------------------------------------------------------------
# 3. get_impact() method
# ---------------------------------------------------------------------------


class TestGetImpact:
    """Tests for the get_impact() method."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_deduplication_works(self):
        """Verify deduplication works (same entity appearing in multiple links)."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Same entity appearing in two different links
        shared_entity = _make_mock_entity("card-1", "CARD")
        link1 = _make_mock_link("card-1", "CARD", entity=shared_entity)
        link2 = _make_mock_link("card-1", "CARD", entity=shared_entity)

        with patch.object(
            lineage,
            "get_downstream",
            new_callable=AsyncMock,
        ) as mock_downstream:
            # get_downstream populates downstream_lineage
            async def _populate_downstream(**kwargs):
                lineage.downstream_lineage = [link1, link2]
                return lineage.downstream_lineage

            mock_downstream.side_effect = _populate_downstream

            result = await lineage.get_impact()

            # Should be deduplicated — only one entry for card-1
            assert len(result) == 1
            assert result[0].id == "card-1"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_entity_types_filter(self):
        """Verify entity_types filter works."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        card_entity = _make_mock_entity("card-1", "CARD")
        page_entity = _make_mock_entity("page-1", "PAGE")
        ds_entity = _make_mock_entity("ds-2", "DATA_SOURCE")

        card_link = _make_mock_link("card-1", "CARD", entity=card_entity)
        page_link = _make_mock_link("page-1", "PAGE", entity=page_entity)
        ds_link = _make_mock_link("ds-2", "DATA_SOURCE", entity=ds_entity)

        with patch.object(
            lineage,
            "get_downstream",
            new_callable=AsyncMock,
        ) as mock_downstream:

            async def _populate_downstream(**kwargs):
                lineage.downstream_lineage = [card_link, page_link, ds_link]
                return lineage.downstream_lineage

            mock_downstream.side_effect = _populate_downstream

            # Filter for only CARD types
            result = await lineage.get_impact(entity_types=["CARD"])

            assert len(result) == 1
            assert result[0].entity_type == "CARD"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_parent_entity_excluded(self):
        """Verify parent entity is EXCLUDED from results."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Root link with parent entity
        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent)
        card_link = _make_mock_link("card-1", "CARD")

        with patch.object(
            lineage,
            "get_downstream",
            new_callable=AsyncMock,
        ) as mock_downstream:

            async def _populate_downstream(**kwargs):
                lineage.downstream_lineage = [root_link, card_link]
                return lineage.downstream_lineage

            mock_downstream.side_effect = _populate_downstream

            result = await lineage.get_impact()

            # Parent entity should be excluded
            assert all(str(e.id) != str(parent.id) for e in result)
            # Only the card should remain
            assert len(result) == 1
            assert result[0].id == "card-1"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_entity_type_none_handled_in_dedup_key(self):
        """Verify entity_type=None is handled in dedup key."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Entity with entity_type=None
        entity_no_type = types.SimpleNamespace()
        entity_no_type.id = "unknown-1"
        entity_no_type.entity_type = None

        link_no_type = _make_mock_link("unknown-1", "CARD", entity=entity_no_type)

        with patch.object(
            lineage,
            "get_downstream",
            new_callable=AsyncMock,
        ) as mock_downstream:

            async def _populate_downstream(**kwargs):
                lineage.downstream_lineage = [link_no_type]
                return lineage.downstream_lineage

            mock_downstream.side_effect = _populate_downstream

            result = await lineage.get_impact()

            # Should not crash; entity with None entity_type should be included
            assert len(result) == 1
            assert result[0].id == "unknown-1"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_links_with_none_entity_skipped(self):
        """Verify links where entity is None are skipped."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        card_entity = _make_mock_entity("card-1", "CARD")
        card_link = _make_mock_link("card-1", "CARD", entity=card_entity)

        # Link with entity=None (e.g., entity fetch failed)
        link_no_entity = _make_mock_link("missing-1", "CARD", entity=None)

        with patch.object(
            lineage,
            "get_downstream",
            new_callable=AsyncMock,
        ) as mock_downstream:

            async def _populate_downstream(**kwargs):
                lineage.downstream_lineage = [card_link, link_no_entity]
                return lineage.downstream_lineage

            mock_downstream.side_effect = _populate_downstream

            result = await lineage.get_impact()

            # Only the card with a real entity should be included
            assert len(result) == 1
            assert result[0].id == "card-1"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_max_depth_passed_to_get_downstream(self):
        """Verify max_depth is passed through to get_downstream."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        with patch.object(
            lineage,
            "get_downstream",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_downstream:
            await lineage.get_impact(max_depth=3)

            mock_downstream.assert_called_once()
            call_kwargs = mock_downstream.call_args
            assert call_kwargs.kwargs.get("max_depth") == 3

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_empty_impact_returns_empty_list(self):
        """Verify empty impact returns empty list."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        with patch.object(
            lineage,
            "get_downstream",
            new_callable=AsyncMock,
        ) as mock_downstream:

            async def _populate_empty_downstream(**kwargs):
                lineage.downstream_lineage = []
                return []

            mock_downstream.side_effect = _populate_empty_downstream

            result = await lineage.get_impact()

            assert result == []


# ---------------------------------------------------------------------------
# 4. DomoLineage_Card._get_immediate_dependents()
# ---------------------------------------------------------------------------


class TestCardGetImmediateDependents:
    """Tests for DomoLineage_Card._get_immediate_dependents()."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_returns_page_links(self):
        """Verify it returns DomoLineageLink_Page objects."""
        from domolibrary.classes.DomoCard.lineage import DomoLineage_Card
        from domolibrary.classes.DomoPage.lineage import DomoLineageLink_Page

        parent = _make_mock_entity("card-1", "CARD")
        lineage = DomoLineage_Card(auth=parent.auth, parent=parent)

        # Create mock pages
        page1 = _make_mock_entity("page-1", "PAGE")
        page2 = _make_mock_entity("page-2", "PAGE")

        # Mock Pages attribute
        mock_pages_manager = MagicMock()
        mock_pages_manager.get = AsyncMock(return_value=[page1, page2])
        parent.Pages = mock_pages_manager

        result = await lineage._get_immediate_dependents()

        assert len(result) == 2
        assert all(isinstance(link, DomoLineageLink_Page) for link in result)
        assert result[0].id == "page-1"
        assert result[1].id == "page-2"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_returns_empty_when_pages_is_none(self):
        """Verify it returns empty list when Pages is None."""
        from domolibrary.classes.DomoCard.lineage import DomoLineage_Card

        parent = _make_mock_entity("card-1", "CARD")
        lineage = DomoLineage_Card(auth=parent.auth, parent=parent)

        # Pages is None
        parent.Pages = None

        result = await lineage._get_immediate_dependents()

        assert result == []

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_returns_empty_when_pages_get_returns_empty(self):
        """Verify it returns empty list when Pages.get() returns no pages."""
        from domolibrary.classes.DomoCard.lineage import DomoLineage_Card

        parent = _make_mock_entity("card-1", "CARD")
        lineage = DomoLineage_Card(auth=parent.auth, parent=parent)

        mock_pages_manager = MagicMock()
        mock_pages_manager.get = AsyncMock(return_value=[])
        parent.Pages = mock_pages_manager

        result = await lineage._get_immediate_dependents()

        assert result == []


# ---------------------------------------------------------------------------
# 5. DomoLineage_Page.get_downstream()
# ---------------------------------------------------------------------------


class TestPageGetDownstream:
    """Tests for DomoLineage_Page.get_downstream()."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_accesses_parent_publication_not_publication(self):
        """Verify it accesses parent_publication (not publication) from Federation."""
        from domolibrary.classes.DomoPage.lineage import DomoLineage_Page

        parent = _make_mock_entity("page-1", "PAGE")
        lineage = DomoLineage_Page(auth=parent.auth, parent=parent)

        # Set up Federation with parent_publication
        mock_publication = MagicMock()
        mock_publication.id = "pub-1"
        mock_publication.entity_type = "PUBLICATION"

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = MagicMock()
        mock_federation.parent_publication = mock_publication
        # Also set .publication to None to verify it's NOT used
        mock_federation.publication = None

        parent.Federation = mock_federation

        # Mock the base class get_downstream to return empty
        with patch(
            "domolibrary.classes.DomoPage.lineage.DomoLineage.get_downstream",
            new_callable=AsyncMock,
            return_value=[],
        ):
            result = await lineage.get_downstream()

            # Should have found the publication via parent_publication
            pub_links = [link for link in result if link.type == "PUBLICATION"]
            assert len(pub_links) == 1
            assert pub_links[0].id == "pub-1"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_falls_back_to_base_when_no_federation(self):
        """Verify it falls back to base class when no federation."""
        from domolibrary.classes.DomoPage.lineage import DomoLineage_Page

        parent = _make_mock_entity("page-1", "PAGE")
        lineage = DomoLineage_Page(auth=parent.auth, parent=parent)

        # No Federation attribute
        parent.Federation = None

        # Mock the base class get_downstream
        base_link = _make_mock_link("ds-1", "DATA_SOURCE")
        with patch(
            "domolibrary.classes.DomoPage.lineage.DomoLineage.get_downstream",
            new_callable=AsyncMock,
            return_value=[base_link],
        ):
            result = await lineage.get_downstream()

            # Should have returned the base class result
            assert len(result) >= 1

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_no_federation_attribute_at_all(self):
        """Verify it handles parent without Federation attribute gracefully."""
        from domolibrary.classes.DomoPage.lineage import DomoLineage_Page

        parent = _make_mock_entity("page-1", "PAGE")
        lineage = DomoLineage_Page(auth=parent.auth, parent=parent)

        # Remove Federation attribute entirely
        if hasattr(parent, "Federation"):
            delattr(parent, "Federation")

        with patch(
            "domolibrary.classes.DomoPage.lineage.DomoLineage.get_downstream",
            new_callable=AsyncMock,
            return_value=[],
        ):
            result = await lineage.get_downstream()

            # Should not crash, should return empty or base result
            assert isinstance(result, list)

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_federation_not_published(self):
        """Verify it handles Federation that exists but is not published."""
        from domolibrary.classes.DomoPage.lineage import DomoLineage_Page

        parent = _make_mock_entity("page-1", "PAGE")
        lineage = DomoLineage_Page(auth=parent.auth, parent=parent)

        mock_federation = MagicMock()
        mock_federation.is_published = False
        parent.Federation = mock_federation

        with patch(
            "domolibrary.classes.DomoPage.lineage.DomoLineage.get_downstream",
            new_callable=AsyncMock,
            return_value=[],
        ):
            result = await lineage.get_downstream()

            # No publication links should be added since not published
            pub_links = [link for link in result if link.type == "PUBLICATION"]
            assert len(pub_links) == 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_immediate_dependents_set_to_publication_links(self):
        """Verify immediate_dependents is set to publication links."""
        from domolibrary.classes.DomoPage.lineage import DomoLineage_Page

        parent = _make_mock_entity("page-1", "PAGE")
        lineage = DomoLineage_Page(auth=parent.auth, parent=parent)

        mock_publication = MagicMock()
        mock_publication.id = "pub-1"
        mock_publication.entity_type = "PUBLICATION"

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = MagicMock()
        mock_federation.parent_publication = mock_publication

        parent.Federation = mock_federation

        with patch(
            "domolibrary.classes.DomoPage.lineage.DomoLineage.get_downstream",
            new_callable=AsyncMock,
            return_value=[],
        ):
            await lineage.get_downstream()

            # immediate_dependents should be the publication links
            assert len(lineage.immediate_dependents) == 1
            assert lineage.immediate_dependents[0].type == "PUBLICATION"


# ---------------------------------------------------------------------------
# 6. to_dict() with downstream
# ---------------------------------------------------------------------------


class TestToDictWithDownstream:
    """Tests for to_dict() serialization with downstream data."""

    @pytest.mark.unit
    def test_downstream_lineage_key_appears_when_populated(self):
        """Verify downstreamLineage key appears when populated."""
        lineage = _make_lineage_instance()

        card_link = _make_mock_link("card-1", "CARD")
        lineage.downstream_lineage = [card_link]

        result = lineage.to_dict()

        assert "downstreamLineage" in result
        assert len(result["downstreamLineage"]) == 1

    @pytest.mark.unit
    def test_downstream_lineage_key_absent_when_empty(self):
        """Verify downstreamLineage key is absent when not populated."""
        lineage = _make_lineage_instance()

        # downstream_lineage is empty by default
        result = lineage.to_dict()

        assert "downstreamLineage" not in result

    @pytest.mark.unit
    def test_immediate_dependents_key_appears(self):
        """Verify immediateDependents appears when populated."""
        lineage = _make_lineage_instance()

        card_link = _make_mock_link("card-1", "CARD")
        lineage.immediate_dependents = [card_link]

        result = lineage.to_dict()

        assert "immediateDependents" in result
        assert len(result["immediateDependents"]) == 1

    @pytest.mark.unit
    def test_immediate_dependents_empty_list_serialized(self):
        """Verify immediateDependents appears even when empty (it's always serialized)."""
        lineage = _make_lineage_instance()

        result = lineage.to_dict()

        # immediate_dependents is always serialized (it's in the base result dict)
        assert "immediateDependents" in result
        assert result["immediateDependents"] == []

    @pytest.mark.unit
    def test_no_duplicate_keys(self):
        """Verify no duplicate keys in to_dict output."""
        lineage = _make_lineage_instance()

        card_link = _make_mock_link("card-1", "CARD")
        lineage.downstream_lineage = [card_link]
        lineage.immediate_dependents = [card_link]

        result = lineage.to_dict()

        # Check that there are no duplicate keys
        keys = list(result.keys())
        assert len(keys) == len(set(keys))

    @pytest.mark.unit
    def test_snake_case_mode(self):
        """Verify to_dict with return_snake_case=True uses snake_case keys."""
        lineage = _make_lineage_instance()

        card_link = _make_mock_link("card-1", "CARD")
        lineage.downstream_lineage = [card_link]
        lineage.immediate_dependents = [card_link]

        result = lineage.to_dict(return_snake_case=True)

        assert "downstream_lineage" in result
        assert "immediate_dependents" in result

    @pytest.mark.unit
    def test_downstream_link_serialization_structure(self):
        """Verify downstream lineage links are serialized with correct structure."""
        lineage = _make_lineage_instance()

        card_link = _make_mock_link("card-1", "CARD")
        lineage.downstream_lineage = [card_link]

        result = lineage.to_dict()

        dl = result["downstreamLineage"][0]
        assert "id" in dl
        assert "type" in dl
        assert dl["id"] == "card-1"
        assert dl["type"] == "CARD"

    @pytest.mark.unit
    def test_lineage_and_downstream_lineage_both_present(self):
        """Verify both lineage and downstreamLineage can coexist."""
        lineage = _make_lineage_instance()

        upstream_link = _make_mock_link("upstream-ds-1", "DATA_SOURCE")
        downstream_link = _make_mock_link("card-1", "CARD")

        lineage.lineage = [upstream_link]
        lineage.downstream_lineage = [downstream_link]

        result = lineage.to_dict()

        assert "lineage" in result
        assert "downstreamLineage" in result
        assert len(result["lineage"]) == 1
        assert len(result["downstreamLineage"]) == 1


# ---------------------------------------------------------------------------
# 7. _connect_federated_dependents()
# ---------------------------------------------------------------------------


class TestConnectFederatedDependents:
    """Tests for _connect_federated_dependents() method."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_non_published_entity_returns_lineage_unchanged(self):
        """Verify non-published entities return lineage unchanged."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Not published — Federation is None
        lineage.Federation = None

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent)
        original_lineage = [root_link]

        result = await lineage._connect_federated_dependents(
            original_lineage,
            parent_auth=_make_mock_auth(),
        )

        # Should return the same lineage list unchanged
        assert result == original_lineage

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_published_false_returns_lineage_unchanged(self):
        """Verify entity with Federation.is_published=False returns lineage unchanged."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        mock_federation = MagicMock()
        mock_federation.is_published = False
        lineage.Federation = mock_federation

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent)
        original_lineage = [root_link]

        result = await lineage._connect_federated_dependents(
            original_lineage,
            parent_auth=_make_mock_auth(),
        )

        # Should return the same lineage unchanged
        assert result == original_lineage

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_published_entity_adds_subscriber_dependents(self):
        """Verify published entity gets subscriber entities as dependents."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        # Set up Federation as published
        mock_subscription = MagicMock()
        mock_subscription.id = "sub-1"
        mock_subscription.subscriber_domain = "subscriber.domo.com"
        mock_subscription.publication_id = "pub-1"

        mock_publication = MagicMock()
        mock_publication.id = "pub-1"

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = mock_subscription
        lineage.Federation = mock_federation

        # Mock federation methods
        mock_federation.get_publisher_auth = AsyncMock(return_value=_make_mock_auth())
        mock_federation.get_parent_publication = AsyncMock(
            return_value=mock_publication
        )

        # Mock publication.get_content_details to return subscriber entities
        mock_content_response = MagicMock()
        mock_content_response.response = [
            {
                "contentType": "DATA_SOURCE",
                "subscriberObjectId": "sub-ds-999",
                "publisherObjectId": "ds-1",
            },
        ]
        mock_publication.get_content_details = AsyncMock(
            return_value=mock_content_response
        )

        # Patch the lazy imports at the source module where they are defined
        with (
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Publication",
            ) as MockPubLink,
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Subscription",
            ) as MockSubLink,
        ):
            # Create mock link instances
            mock_pub_link = _make_mock_link("pub-1", "PUBLICATION")
            mock_pub_link.dependents = []
            mock_pub_link.dependencies = []
            MockPubLink.return_value = mock_pub_link

            mock_sub_link = _make_mock_link("sub-1", "SUBSCRIPTION")
            mock_sub_link.dependents = []
            mock_sub_link.dependencies = [mock_pub_link]
            MockSubLink.return_value = mock_sub_link

            root_link = _make_mock_link(
                "ds-1", "DATA_SOURCE", entity=parent, dependents=[]
            )
            original_lineage = [root_link]

            result = await lineage._connect_federated_dependents(
                original_lineage,
                parent_auth=_make_mock_auth(),
            )

            # Verify federation methods were called
            mock_federation.get_publisher_auth.assert_called_once()
            mock_federation.get_parent_publication.assert_called_once()
            mock_publication.get_content_details.assert_called_once()

            # Result should contain federation links
            assert len(result) > len(original_lineage)

            # Root link should have subscriber entity as a dependent
            root_in_result = next(
                (node for node in result if str(node.id) == "ds-1"), None
            )
            assert root_in_result is not None
            # The subscriber entity link should be in the root's dependents
            assert len(root_in_result.dependents) > 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_publisher_auth_failure_returns_lineage_unchanged(self):
        """Verify graceful handling when publisher auth resolution fails."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = MagicMock()
        lineage.Federation = mock_federation

        # Simulate auth resolution failure
        mock_federation.get_publisher_auth = AsyncMock(
            side_effect=ValueError("No auth available")
        )

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent)
        original_lineage = [root_link]

        result = await lineage._connect_federated_dependents(
            original_lineage,
            parent_auth=_make_mock_auth(),
        )

        # Should return lineage unchanged (error swallowed with warning)
        assert result == original_lineage

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_publication_fetch_failure_returns_lineage_unchanged(self):
        """Verify graceful handling when publication fetch fails."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = MagicMock()
        lineage.Federation = mock_federation

        mock_federation.get_publisher_auth = AsyncMock(return_value=_make_mock_auth())
        # Simulate publication fetch failure
        mock_federation.get_parent_publication = AsyncMock(
            side_effect=ValueError("Publication not found")
        )

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent)
        original_lineage = [root_link]

        result = await lineage._connect_federated_dependents(
            original_lineage,
            parent_auth=_make_mock_auth(),
        )

        # Should return lineage unchanged
        assert result == original_lineage

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_content_details_failure_returns_lineage_unchanged(self):
        """Verify graceful handling when content details fetch fails."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        mock_subscription = MagicMock()
        mock_subscription.id = "sub-1"
        mock_subscription.subscriber_domain = "subscriber.domo.com"
        mock_subscription.publication_id = "pub-1"

        mock_publication = MagicMock()
        mock_publication.id = "pub-1"
        # Simulate content details failure
        mock_publication.get_content_details = AsyncMock(
            side_effect=ValueError("Content details unavailable")
        )

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = mock_subscription
        lineage.Federation = mock_federation

        mock_federation.get_publisher_auth = AsyncMock(return_value=_make_mock_auth())
        mock_federation.get_parent_publication = AsyncMock(
            return_value=mock_publication
        )

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent)
        original_lineage = [root_link]

        with (
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Publication",
            ),
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Subscription",
            ),
        ):
            result = await lineage._connect_federated_dependents(
                original_lineage,
                parent_auth=_make_mock_auth(),
            )

            # Should return lineage unchanged (error swallowed with warning)
            assert result == original_lineage

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_no_subscription_returns_lineage_unchanged(self):
        """Verify entity with no subscription returns lineage unchanged."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = None  # No subscription
        lineage.Federation = mock_federation

        # Need to mock get_publisher_auth since it's called before
        # the subscription check
        mock_federation.get_publisher_auth = AsyncMock(return_value=_make_mock_auth())
        mock_federation.get_parent_publication = AsyncMock(
            return_value=MagicMock(id="pub-1")
        )

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent)
        original_lineage = [root_link]

        with (
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Publication",
            ),
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Subscription",
            ),
        ):
            result = await lineage._connect_federated_dependents(
                original_lineage,
                parent_auth=_make_mock_auth(),
            )

            # Should return lineage unchanged (no subscription)
            assert result == original_lineage

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_no_matching_subscriber_entities(self):
        """Verify when no subscriber entities match, no dependents are added to root."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        mock_subscription = MagicMock()
        mock_subscription.id = "sub-1"
        mock_subscription.subscriber_domain = "subscriber.domo.com"
        mock_subscription.publication_id = "pub-1"

        mock_publication = MagicMock()
        mock_publication.id = "pub-1"

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = mock_subscription
        lineage.Federation = mock_federation

        mock_federation.get_publisher_auth = AsyncMock(return_value=_make_mock_auth())
        mock_federation.get_parent_publication = AsyncMock(
            return_value=mock_publication
        )

        # Return content details with no matching subscriber entities
        mock_content_response = MagicMock()
        mock_content_response.response = [
            {
                "contentType": "CARD",  # Different type — won't match DATA_SOURCE
                "subscriberObjectId": "card-999",
                "publisherObjectId": "card-1",
            },
        ]
        mock_publication.get_content_details = AsyncMock(
            return_value=mock_content_response
        )

        with (
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Publication",
            ) as MockPubLink,
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Subscription",
            ) as MockSubLink,
        ):
            mock_pub_link = _make_mock_link("pub-1", "PUBLICATION")
            mock_pub_link.dependents = []
            mock_pub_link.dependencies = []
            MockPubLink.return_value = mock_pub_link

            mock_sub_link = _make_mock_link("sub-1", "SUBSCRIPTION")
            mock_sub_link.dependents = []
            mock_sub_link.dependencies = [mock_pub_link]
            MockSubLink.return_value = mock_sub_link

            root_link = _make_mock_link(
                "ds-1", "DATA_SOURCE", entity=parent, dependents=[]
            )
            original_lineage = [root_link]

            result = await lineage._connect_federated_dependents(
                original_lineage,
                parent_auth=_make_mock_auth(),
            )

            # Federation chain links should still be in the result
            assert len(result) > len(original_lineage)

            # But root link should NOT have subscriber entity dependents
            # (only the federation chain links)
            root_in_result = next(
                (node for node in result if str(node.id) == "ds-1"), None
            )
            assert root_in_result is not None
            # No DATA_SOURCE subscriber entities added as dependents
            ds_dependents = [
                d for d in root_in_result.dependents if d.type == "DATA_SOURCE"
            ]
            assert len(ds_dependents) == 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_builds_root_link_when_missing_from_lineage(self):
        """Verify root link is built if not present in lineage result."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        mock_subscription = MagicMock()
        mock_subscription.id = "sub-1"
        mock_subscription.subscriber_domain = "sub.domo.com"
        mock_subscription.publication_id = "pub-1"

        mock_publication = MagicMock()
        mock_publication.id = "pub-1"
        mock_publication.get_content_details = AsyncMock(
            return_value=MagicMock(response=[])
        )

        mock_federation = MagicMock()
        mock_federation.is_published = True
        mock_federation.subscription = mock_subscription
        lineage.Federation = mock_federation

        mock_federation.get_publisher_auth = AsyncMock(return_value=_make_mock_auth())
        mock_federation.get_parent_publication = AsyncMock(
            return_value=mock_publication
        )

        # Empty lineage — no root link present
        original_lineage = []

        with (
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Publication",
            ) as MockPubLink,
            patch(
                "domolibrary.classes.DomoEverywhere.lineage.DomoLineageLink_Subscription",
            ) as MockSubLink,
        ):
            mock_pub_link = _make_mock_link("pub-1", "PUBLICATION")
            mock_pub_link.dependents = []
            mock_pub_link.dependencies = []
            MockPubLink.return_value = mock_pub_link

            mock_sub_link = _make_mock_link("sub-1", "SUBSCRIPTION")
            mock_sub_link.dependents = []
            mock_sub_link.dependencies = [mock_pub_link]
            MockSubLink.return_value = mock_sub_link

            result = await lineage._connect_federated_dependents(
                original_lineage,
                parent_auth=_make_mock_auth(),
            )

            # A root link should have been created
            root_in_result = next(
                (node for node in result if str(node.id) == "ds-1"), None
            )
            assert root_in_result is not None


# ---------------------------------------------------------------------------
# 8. get_downstream() with federation
# ---------------------------------------------------------------------------


class TestGetDownstreamWithFederation:
    """Tests for get_downstream() with federation parameters."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_no_federation_auth_calls_base_only(self):
        """Verify get_downstream without federation auth only calls base datacenter API."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])

        with (
            patch.object(
                lineage,
                "get_datacenter_lineage",
                new_callable=AsyncMock,
                return_value=[root_link],
            ),
            patch.object(
                lineage,
                "_connect_federated_dependents",
                new_callable=AsyncMock,
            ) as mock_connect,
        ):
            await lineage.get_downstream()

            # _connect_federated_dependents should NOT be called
            # when no parent_auth or parent_auth_retrieval_fn
            mock_connect.assert_not_called()

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_with_parent_auth_calls_connect_federated_dependents(self):
        """Verify get_downstream with parent_auth calls _connect_federated_dependents."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])

        with (
            patch.object(
                lineage,
                "get_datacenter_lineage",
                new_callable=AsyncMock,
                return_value=[root_link],
            ),
            patch.object(
                lineage,
                "_connect_federated_dependents",
                new_callable=AsyncMock,
                return_value=[root_link],
            ) as mock_connect,
        ):
            mock_auth = _make_mock_auth()
            await lineage.get_downstream(parent_auth=mock_auth)

            # _connect_federated_dependents SHOULD be called
            mock_connect.assert_called_once()
            call_kwargs = mock_connect.call_args
            assert call_kwargs.kwargs.get("parent_auth") == mock_auth

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_with_parent_auth_retrieval_fn_calls_connect(self):
        """Verify get_downstream with parent_auth_retrieval_fn calls _connect_federated_dependents."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])

        mock_fn = MagicMock()

        with (
            patch.object(
                lineage,
                "get_datacenter_lineage",
                new_callable=AsyncMock,
                return_value=[root_link],
            ),
            patch.object(
                lineage,
                "_connect_federated_dependents",
                new_callable=AsyncMock,
                return_value=[root_link],
            ) as mock_connect,
        ):
            await lineage.get_downstream(parent_auth_retrieval_fn=mock_fn)

            # _connect_federated_dependents SHOULD be called
            mock_connect.assert_called_once()
            call_kwargs = mock_connect.call_args
            assert call_kwargs.kwargs.get("parent_auth_retrieval_fn") == mock_fn

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_immediate_dependents_updated_after_federation(self):
        """Verify immediate_dependents is updated after federation augmentation."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        root_link = _make_mock_link("ds-1", "DATA_SOURCE", entity=parent, dependents=[])

        # Create a result with a subscriber dependent added by federation
        subscriber_link = _make_mock_link("sub-ds-999", "DATA_SOURCE")
        augmented_root = _make_mock_link(
            "ds-1",
            "DATA_SOURCE",
            entity=parent,
            dependents=[subscriber_link],
        )
        augmented_result = [augmented_root, subscriber_link]

        with (
            patch.object(
                lineage,
                "get_datacenter_lineage",
                new_callable=AsyncMock,
                return_value=[root_link],
            ),
            patch.object(
                lineage,
                "_connect_federated_dependents",
                new_callable=AsyncMock,
                return_value=augmented_result,
            ),
        ):
            await lineage.get_downstream(parent_auth=_make_mock_auth())

            # immediate_dependents should reflect the federated augmentation
            assert len(lineage.immediate_dependents) == 1
            assert lineage.immediate_dependents[0].id == "sub-ds-999"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_backward_compatible_without_federation(self):
        """Verify get_downstream() without federation works identically to before."""
        parent = _make_mock_entity("ds-1", "DATA_SOURCE")
        lineage = _make_lineage_instance(parent)

        card_link = _make_mock_link("card-1", "CARD")
        root_link = _make_mock_link(
            "ds-1",
            "DATA_SOURCE",
            entity=parent,
            dependents=[card_link],
        )

        with patch.object(
            lineage,
            "get_datacenter_lineage",
            new_callable=AsyncMock,
            return_value=[root_link, card_link],
        ):
            await lineage.get_downstream()

            # Should work exactly as before
            assert len(lineage.downstream_lineage) == 2
            assert len(lineage.immediate_dependents) == 1
            assert lineage.immediate_dependents[0].id == "card-1"
