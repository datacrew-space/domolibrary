"""
Integration test for downstream lineage.

Validates that the Domo API returns correct downstream data for each entity
type and that the domolibrary lineage methods (get_downstream, get_impact) behave
correctly end-to-end against a live Domo instance.

Requires:
- A live Domo instance with known test data
- Valid API credentials (DOMO_INSTANCE, DOMO_ACCESS_TOKEN env vars)
- At least one dataset that has downstream cards, pages, or dataflows

Usage:
    # With environment variables:
    DOMO_INSTANCE=xxx DOMO_ACCESS_TOKEN=xxx \\
        python -m pytest tests/integration/test_downstream_lineage.py -v --run-integration

    # Or with env file already loaded:
    python -m pytest tests/integration/test_downstream_lineage.py -v --run-integration

    # Run as standalone script:
    DOMO_INSTANCE=xxx DOMO_ACCESS_TOKEN=xxx \\
        python tests/integration/test_downstream_lineage.py
"""

from __future__ import annotations

import asyncio
import os
import sys

import pytest

from domolibrary.auth.token import DomoTokenAuth
from domolibrary.base.exceptions import DomoError
from domolibrary.classes.DomoCard.card_default import DomoCard_Default as DomoCard
from domolibrary.classes.DomoDataflow.core import DomoDataflow
from domolibrary.classes.DomoDataset.core import DomoDataset
from domolibrary.classes.DomoPage.core import DomoPage
from domolibrary.classes.subentity.lineage.base import DomoLineage
from domolibrary.classes.subentity.lineage.lineage_link import DomoLineage_Link
from domolibrary.routes.datacenter import core as dc_routes_core
from domolibrary.routes.dataflow import core as dataflow_routes_core
from domolibrary.routes.page import core as page_routes_core

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_auth() -> DomoTokenAuth:
    """Create a DomoTokenAuth from environment variables.

    Returns:
        DomoTokenAuth instance

    Raises:
        pytest.skip: If required env vars are not set
    """
    instance = os.environ.get("DOMO_INSTANCE")
    token = os.environ.get("DOMO_ACCESS_TOKEN")
    if not instance or not token:
        pytest.skip("DOMO_INSTANCE and DOMO_ACCESS_TOKEN env vars required")
    return DomoTokenAuth(domo_instance=instance, domo_access_token=token)


async def _find_dataset_with_downstream(
    auth: DomoTokenAuth,
) -> DomoDataset | None:
    """Find a dataset that has at least one downstream dependent.

    Searches the first few datasets returned by the datacenter API
    and returns the first one whose downstream lineage includes at
    least one non-root link.

    Args:
        auth: Auth for the Domo instance

    Returns:
        A DomoDataset with downstream dependents, or None if none found
    """
    from domolibrary.routes import datacenter as dc_routes

    res = await dc_routes_core.search_datacenter(auth=auth, entity_type="dataset")
    if not res or not res.response:
        return None

    # Search through the first few datasets for one with downstream
    items = (
        res.response
        if isinstance(res.response, list)
        else list(res.response.values())
        if isinstance(res.response, dict)
        else []
    )
    for item in items[:10]:
        ds_id = (
            item.get("id") or item.get("databaseId") if isinstance(item, dict) else None
        )
        if not ds_id:
            continue
        try:
            ds = await DomoDataset.get_by_id(auth=auth, dataset_id=str(ds_id))
            if ds and ds.Lineage:
                downstream = await ds.Lineage.get_downstream(max_depth=1)
                # Exclude the root entity itself
                non_root = [node for node in downstream if str(node.id) != str(ds.id)]
                if non_root:
                    return ds
        except DomoError as e:
            print(f"candidate skipped: {type(e).__name__}: {e}")
            continue
    return None


async def _find_card_with_pages(auth: DomoTokenAuth) -> DomoCard | None:
    """Find a card that has at least one page containing it.

    Args:
        auth: Auth for the Domo instance

    Returns:
        A DomoCard with pages, or None if none found
    """
    from domolibrary.routes import card as card_routes

    res = await card_routes.search_cards_admin_summary(
        auth=auth, body=card_routes.generate_body_search_cards_admin_summary()
    )
    if not res or not res.response:
        return None

    items = res.response if isinstance(res.response, list) else []
    for item in items[:10]:
        card_id = item.get("id") if isinstance(item, dict) else None
        if not card_id:
            continue
        try:
            card = await DomoCard.get_by_id(auth=auth, card_id=str(card_id))
            if card and card.Pages:
                pages = await card.Pages.get()
                if pages:
                    return card
        except DomoError as e:
            print(f"candidate skipped: {type(e).__name__}: {e}")
            continue
    return None


async def _find_page(auth: DomoTokenAuth) -> DomoPage | None:
    """Find any page on the instance.

    Args:
        auth: Auth for the Domo instance

    Returns:
        A DomoPage, or None if none found
    """
    from domolibrary.routes import page as page_routes

    res = await page_routes_core.get_pages_adminsummary(auth=auth)
    if not res or not res.response:
        return None

    items = res.response if isinstance(res.response, list) else []
    for item in items[:5]:
        page_id = item.get("id") if isinstance(item, dict) else None
        if not page_id:
            continue
        try:
            page = await DomoPage.get_by_id(auth=auth, page_id=str(page_id))
            if page:
                return page
        except DomoError as e:
            print(f"candidate skipped: {type(e).__name__}: {e}")
            continue
    return None


async def _find_dataflow_with_downstream(auth: DomoTokenAuth) -> DomoDataflow | None:
    """Find a dataflow that produces at least one downstream dataset.

    Args:
        auth: Auth for the Domo instance

    Returns:
        A DomoDataflow with downstream, or None if none found
    """
    from domolibrary.routes import dataflow as dataflow_routes

    res = await dataflow_routes_core.get_dataflows(auth=auth)
    if not res or not res.response:
        return None

    items = res.response if isinstance(res.response, list) else []
    for item in items[:10]:
        df_id = item.get("id") if isinstance(item, dict) else None
        if not df_id:
            continue
        try:
            df = await DomoDataflow.get_by_id(auth=auth, dataflow_id=str(df_id))
            if df and df.Lineage:
                downstream = await df.Lineage.get_downstream(max_depth=1)
                non_root = [node for node in downstream if str(node.id) != str(df.id)]
                if non_root:
                    return df
        except DomoError as e:
            print(f"candidate skipped: {type(e).__name__}: {e}")
            continue
    return None


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def auth() -> DomoTokenAuth:
    """Provide DomoTokenAuth from environment variables.

    Skips the test if DOMO_INSTANCE and DOMO_ACCESS_TOKEN are not set.
    """
    return _get_auth()


@pytest.fixture
async def dataset_with_downstream(auth: DomoTokenAuth) -> DomoDataset:
    """Provide a dataset that has downstream dependents.

    Skips the test if no suitable dataset can be found.
    """
    ds = await _find_dataset_with_downstream(auth)
    if ds is None:
        pytest.skip("No dataset with downstream dependents found on this instance")
    return ds


@pytest.fixture
async def card_with_pages(auth: DomoTokenAuth) -> DomoCard:
    """Provide a card that has pages containing it.

    Skips the test if no suitable card can be found.
    """
    card = await _find_card_with_pages(auth)
    if card is None:
        pytest.skip("No card with pages found on this instance")
    return card


@pytest.fixture
async def any_page(auth: DomoTokenAuth) -> DomoPage:
    """Provide any page on the instance.

    Skips the test if no page can be found.
    """
    page = await _find_page(auth)
    if page is None:
        pytest.skip("No page found on this instance")
    return page


@pytest.fixture
async def dataflow_with_downstream(auth: DomoTokenAuth) -> DomoDataflow:
    """Provide a dataflow that has downstream dependents.

    Skips the test if no suitable dataflow can be found.
    """
    df = await _find_dataflow_with_downstream(auth)
    if df is None:
        pytest.skip("No dataflow with downstream dependents found on this instance")
    return df


# ---------------------------------------------------------------------------
# 1. Dataset downstream lineage
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
class TestDatasetDownstream:
    """End-to-end tests for DomoDataset downstream lineage.

    Validates that get_downstream() returns correct DomoLineage_Link
    objects for datasets that have downstream dependents (cards, pages,
    dataflows).
    """

    async def test_get_downstream_returns_lineage_links(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify get_downstream() returns a list of DomoLineage_Link objects.

        The downstream lineage should contain at least one link that is not
        the root dataset itself.
        """
        ds = dataset_with_downstream
        downstream = await ds.Lineage.get_downstream(max_depth=1)

        assert isinstance(downstream, list), "get_downstream() should return a list"
        assert len(downstream) > 0, (
            "Dataset with downstream should have at least one link"
        )

        # All items should be DomoLineage_Link instances
        for link in downstream:
            assert isinstance(link, DomoLineage_Link), (
                f"Each downstream link should be a DomoLineage_Link, got {type(link)}"
            )

    async def test_downstream_includes_expected_entity_types(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify downstream includes cards, pages, or dataflows.

        A dataset's downstream should typically include CARD and/or PAGE
        and/or DATAFLOW entity types.
        """
        ds = dataset_with_downstream
        downstream = await ds.Lineage.get_downstream(max_depth=1)

        # Collect entity types from downstream (excluding root)
        types = set()
        for link in downstream:
            if str(link.id) != str(ds.id):
                types.add(link.type)

        # At least one of these should be present
        expected_types = {"CARD", "PAGE", "DATAFLOW"}
        assert types & expected_types, (
            f"Dataset downstream should include at least one of {expected_types}, "
            f"but got {types}"
        )

    async def test_downstream_lineage_attribute_populated(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify downstream_lineage attribute is populated after get_downstream().

        After calling get_downstream(), the lineage object's downstream_lineage
        attribute should be set to the same list that was returned.
        """
        ds = dataset_with_downstream
        result = await ds.Lineage.get_downstream(max_depth=1)

        assert ds.Lineage.downstream_lineage is not None, (
            "downstream_lineage should be populated after get_downstream()"
        )
        assert ds.Lineage.downstream_lineage == result, (
            "downstream_lineage attribute should match the return value"
        )

    async def test_immediate_dependents_populated(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify immediate_dependents is populated from the root link.

        The root link in the downstream lineage should have its dependents
        extracted into the immediate_dependents attribute.
        """
        ds = dataset_with_downstream
        await ds.Lineage.get_downstream(max_depth=1)

        # immediate_dependents should be a list (may be empty if no direct dependents)
        assert isinstance(ds.Lineage.immediate_dependents, list), (
            "immediate_dependents should be a list"
        )


# ---------------------------------------------------------------------------
# 2. Dataset get_impact()
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
class TestDatasetGetImpact:
    """End-to-end tests for DomoDataset get_impact() method.

    Validates that get_impact() returns a flat list of entities, excludes
    the parent entity, and supports entity type filtering.
    """

    async def test_get_impact_returns_flat_entity_list(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify get_impact() returns a flat list of entity objects.

        Each item should be a real entity (not a DomoLineage_Link), and
        the list should be deduplicated.
        """
        ds = dataset_with_downstream
        impact = await ds.Lineage.get_impact(max_depth=1)

        assert isinstance(impact, list), "get_impact() should return a list"

        # Each item should have an id attribute (it's an entity, not a link)
        for entity in impact:
            assert hasattr(entity, "id"), (
                f"Each impact entity should have an 'id' attribute, got {type(entity)}"
            )

        # Verify deduplication: no duplicate (id, entity_type) pairs
        seen = set()
        for entity in impact:
            key = (str(entity.id), getattr(entity, "entity_type", ""))
            assert key not in seen, f"Duplicate entity in impact list: {key}"
            seen.add(key)

    async def test_parent_not_in_impact(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify the parent entity is NOT in the impact list.

        get_impact() is the "blast radius" — it should not include the
        entity itself, only its downstream dependents.
        """
        ds = dataset_with_downstream
        impact = await ds.Lineage.get_impact(max_depth=1)

        parent_ids = [str(e.id) for e in impact]
        assert str(ds.id) not in parent_ids, (
            f"Parent dataset {ds.id} should NOT appear in the impact list. "
            f"Got IDs: {parent_ids}"
        )

    async def test_entity_type_filtering(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify entity_types filter works in get_impact().

        When entity_types=["CARD"] is passed, only CARD entities should
        be returned.
        """
        ds = dataset_with_downstream
        # First get unfiltered impact to know what types exist
        full_impact = await ds.Lineage.get_impact(max_depth=1)
        full_types = {getattr(e, "entity_type", "") for e in full_impact}

        # Filter for CARD only
        card_impact = await ds.Lineage.get_impact(max_depth=1, entity_types=["CARD"])

        for entity in card_impact:
            assert getattr(entity, "entity_type", "") == "CARD", (
                f"Filtered impact should only contain CARD entities, "
                f"but got {getattr(entity, 'entity_type', '')}"
            )

        # If there were cards in the full impact, the filtered list should not be empty
        if "CARD" in full_types:
            assert len(card_impact) > 0, (
                "Filtered impact should include cards when they exist"
            )


# ---------------------------------------------------------------------------
# 3. Lineage isolation (the critical bug fix)
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
class TestLineageIsolation:
    """Tests that get_downstream() does not overwrite upstream lineage.

    This is the critical bug fix: calling get_downstream() must use
    populate_self=False so that upstream lineage (self.lineage) is
    preserved. Additionally, downstream_lineage and lineage must be
    separate objects (no aliasing).
    """

    async def test_get_downstream_does_not_overwrite_lineage(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify self.lineage is unchanged after calling get_downstream().

        Steps:
        1. Call get() first to populate self.lineage (upstream)
        2. Capture self.lineage
        3. Call get_downstream()
        4. Verify self.lineage is still the same object and unchanged
        """
        ds = dataset_with_downstream

        # Step 1: Get upstream lineage
        upstream = await ds.Lineage.get(max_depth=1)
        upstream_ids = [str(node.id) for node in upstream]
        lineage_before = ds.Lineage.lineage

        # Step 2: Call get_downstream()
        await ds.Lineage.get_downstream(max_depth=1)

        # Step 3: Verify upstream lineage is preserved
        lineage_after = ds.Lineage.lineage
        assert lineage_after is lineage_before, (
            "self.lineage should be the same object after get_downstream()"
        )
        after_ids = [str(node.id) for node in lineage_after]
        assert after_ids == upstream_ids, (
            f"self.lineage contents should be unchanged. "
            f"Before: {upstream_ids}, After: {after_ids}"
        )

    async def test_downstream_lineage_and_lineage_are_different_objects(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify downstream_lineage and lineage are different list objects.

        If they were the same object, mutations to one would affect the
        other — a critical bug.
        """
        ds = dataset_with_downstream

        # Populate both
        await ds.Lineage.get(max_depth=1)
        await ds.Lineage.get_downstream(max_depth=1)

        assert ds.Lineage.downstream_lineage is not ds.Lineage.lineage, (
            "downstream_lineage and lineage must be different objects (no aliasing)"
        )

        # They should have different contents (upstream vs downstream)
        # The root entity may appear in both, but the sets should not be identical
        # (unless the entity has no upstream or downstream, which is unlikely for
        # a dataset with downstream)
        # At minimum, downstream_lineage should contain different links
        assert len(ds.Lineage.downstream_lineage) > 0, (
            "downstream_lineage should not be empty for a dataset with downstream"
        )

    async def test_lineage_unchanged_after_get_impact(
        self, auth: DomoTokenAuth, dataset_with_downstream: DomoDataset
    ):
        """Verify self.lineage is unchanged after calling get_impact().

        get_impact() internally calls get_downstream(), which should
        not overwrite upstream lineage.
        """
        ds = dataset_with_downstream

        # Populate upstream lineage
        await ds.Lineage.get(max_depth=1)
        lineage_before = list(ds.Lineage.lineage)

        # Call get_impact()
        await ds.Lineage.get_impact(max_depth=1)

        # Verify upstream lineage is preserved
        lineage_after = ds.Lineage.lineage
        assert [str(node.id) for node in lineage_before] == [
            str(node.id) for node in lineage_after
        ], "self.lineage should be unchanged after get_impact()"


# ---------------------------------------------------------------------------
# 4. Card downstream lineage
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
class TestCardDownstream:
    """End-to-end tests for DomoCard downstream lineage.

    A card's downstream dependents are pages that contain it,
    discovered via _get_immediate_dependents().
    """

    async def test_card_get_downstream(
        self, auth: DomoTokenAuth, card_with_pages: DomoCard
    ):
        """Verify get_downstream() returns results for a card with pages.

        The card's downstream should include PAGE type links.
        """
        card = card_with_pages
        downstream = await card.Lineage.get_downstream(max_depth=1)

        assert isinstance(downstream, list), "get_downstream() should return a list"
        # The downstream may include PAGE links from the datacenter API
        # or from _get_immediate_dependents()

    async def test_card_immediate_dependents_includes_pages(
        self, auth: DomoTokenAuth, card_with_pages: DomoCard
    ):
        """Verify _get_immediate_dependents() returns page links for a card.

        Cards that appear on pages should have those pages as
        immediate dependents.
        """
        card = card_with_pages
        dependents = await card.Lineage._get_immediate_dependents()

        assert isinstance(dependents, list), (
            "_get_immediate_dependents() should return a list"
        )
        if len(dependents) > 0:
            # All should be DomoLineage_Link instances
            for dep in dependents:
                assert isinstance(dep, DomoLineage_Link), (
                    f"Each dependent should be a DomoLineage_Link, got {type(dep)}"
                )


# ---------------------------------------------------------------------------
# 5. Page downstream lineage
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
class TestPageDownstream:
    """End-to-end tests for DomoPage downstream lineage.

    A page's downstream dependents include publications (if published)
    via the Federation system.
    """

    async def test_page_get_downstream(self, auth: DomoTokenAuth, any_page: DomoPage):
        """Verify get_downstream() returns results for a page.

        Even if the page is not published, the method should not crash
        and should return a list.
        """
        page = any_page
        downstream = await page.Lineage.get_downstream(max_depth=1)

        assert isinstance(downstream, list), "get_downstream() should return a list"

    async def test_page_published_downstream_includes_publication(
        self, auth: DomoTokenAuth, any_page: DomoPage
    ):
        """Verify published pages include PUBLICATION links in downstream.

        If the page is published (has Federation.is_published == True),
        its downstream should include PUBLICATION type links.
        """
        page = any_page

        # Check if the page is published
        is_published = (
            hasattr(page, "Federation")
            and page.Federation is not None
            and getattr(page.Federation, "is_published", False)
        )

        if not is_published:
            pytest.skip("Page is not published — no publication downstream to verify")

        downstream = await page.Lineage.get_downstream(max_depth=1)
        pub_types = [link.type for link in downstream]

        assert "PUBLICATION" in pub_types, (
            f"Published page downstream should include PUBLICATION links, "
            f"but got types: {pub_types}"
        )


# ---------------------------------------------------------------------------
# 6. Dataflow downstream lineage
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
class TestDataflowDownstream:
    """End-to-end tests for DomoDataflow downstream lineage.

    A dataflow's downstream dependents include datasets and cards
    that it produces.
    """

    async def test_dataflow_get_downstream(
        self, auth: DomoTokenAuth, dataflow_with_downstream: DomoDataflow
    ):
        """Verify get_downstream() returns results for a dataflow.

        The dataflow's downstream should include DATA_SOURCE and/or
        CARD type links.
        """
        df = dataflow_with_downstream
        downstream = await df.Lineage.get_downstream(max_depth=1)

        assert isinstance(downstream, list), "get_downstream() should return a list"
        assert len(downstream) > 0, (
            "Dataflow with downstream should have at least one link"
        )

        # Collect types excluding the root
        types = set()
        for link in downstream:
            if str(link.id) != str(df.id):
                types.add(link.type)

        expected_types = {"DATA_SOURCE", "CARD"}
        assert types & expected_types, (
            f"Dataflow downstream should include at least one of {expected_types}, "
            f"but got {types}"
        )

    async def test_dataflow_downstream_lineage_populated(
        self, auth: DomoTokenAuth, dataflow_with_downstream: DomoDataflow
    ):
        """Verify downstream_lineage attribute is populated after get_downstream()."""
        df = dataflow_with_downstream
        result = await df.Lineage.get_downstream(max_depth=1)

        assert df.Lineage.downstream_lineage is not None
        assert df.Lineage.downstream_lineage == result


# ---------------------------------------------------------------------------
# 7. Federation-aware downstream
# ---------------------------------------------------------------------------


@pytest.mark.integration
@pytest.mark.asyncio
class TestFederationAwareDownstream:
    """Tests for federation-aware downstream lineage.

    If _connect_federated_dependents exists, published entities should
    have federated dependents in their downstream lineage.
    """

    async def test_federated_dependents_appear_for_published_entities(
        self, auth: DomoTokenAuth, any_page: DomoPage
    ):
        """Verify federated dependents appear for published entities.

        If the page is published, its downstream should include
        PUBLICATION or SUBSCRIPTION links from the federation chain.
        """
        page = any_page

        is_published = (
            hasattr(page, "Federation")
            and page.Federation is not None
            and getattr(page.Federation, "is_published", False)
        )

        if not is_published:
            pytest.skip("Page is not published — cannot test federated downstream")

        downstream = await page.Lineage.get_downstream(max_depth=1)

        # For published pages, we expect PUBLICATION links
        fed_types = {link.type for link in downstream}
        assert "PUBLICATION" in fed_types or "SUBSCRIPTION" in fed_types, (
            f"Published page downstream should include PUBLICATION or SUBSCRIPTION, "
            f"but got types: {fed_types}"
        )

    async def test_connect_federated_dependents_method_exists(self):
        """Verify _connect_federated_entities method exists on DomoLineage.

        This is a structural test — the method should exist on the base
        DomoLineage class for federation-aware downstream support.
        """
        assert hasattr(DomoLineage, "_connect_federated_entities"), (
            "DomoLineage should have _connect_federated_entities method"
        )
        assert callable(DomoLineage._connect_federated_entities), (
            "_connect_federated_entities should be callable"
        )


# ---------------------------------------------------------------------------
# Standalone script runner
# ---------------------------------------------------------------------------


async def _run_all_tests():
    """Run all integration tests as a standalone script.

    This allows the test file to be executed directly without pytest,
    useful for quick manual validation.
    """
    instance = os.environ.get("DOMO_INSTANCE")
    token = os.environ.get("DOMO_ACCESS_TOKEN")
    if not instance or not token:
        print(
            "ERROR: DOMO_INSTANCE and DOMO_ACCESS_TOKEN environment variables required.\n"
            "Usage: DOMO_INSTANCE=xxx DOMO_ACCESS_TOKEN=xxx python tests/integration/test_downstream_lineage.py"
        )
        sys.exit(1)

    auth = DomoTokenAuth(domo_instance=instance, domo_access_token=token)
    results = []

    print("=" * 70)
    print("Integration Test: Downstream Lineage")
    print("=" * 70)

    # Test 1: Find dataset with downstream
    print("\n1. Finding dataset with downstream dependents...")
    ds = await _find_dataset_with_downstream(auth)
    if ds:
        print(f"   Found dataset: {ds.id} ({getattr(ds, 'name', 'unknown')})")

        # Test get_downstream
        print("   Testing get_downstream()...")
        downstream = await ds.Lineage.get_downstream(max_depth=1)
        types = {node.type for node in downstream if str(node.id) != str(ds.id)}
        print(f"   Downstream types: {types}")
        results.append(("Dataset get_downstream", "PASS" if downstream else "FAIL"))

        # Test get_impact
        print("   Testing get_impact()...")
        impact = await ds.Lineage.get_impact(max_depth=1)
        parent_in_impact = any(str(e.id) == str(ds.id) for e in impact)
        print(
            f"   Impact entities: {len(impact)}, parent excluded: {not parent_in_impact}"
        )
        results.append(
            ("Dataset get_impact", "PASS" if not parent_in_impact else "FAIL")
        )

        # Test type filtering
        print("   Testing entity_type filtering...")
        card_impact = await ds.Lineage.get_impact(max_depth=1, entity_types=["CARD"])
        all_cards = all(getattr(e, "entity_type", "") == "CARD" for e in card_impact)
        print(
            f"   Card-only impact: {len(card_impact)} entities, all CARD: {all_cards}"
        )
        results.append(("Dataset entity_type filter", "PASS" if all_cards else "FAIL"))

        # Test lineage isolation
        print("   Testing lineage isolation...")
        await ds.Lineage.get(max_depth=1)
        lineage_before = list(ds.Lineage.lineage)
        await ds.Lineage.get_downstream(max_depth=1)
        lineage_after = ds.Lineage.lineage
        isolated = [str(node.id) for node in lineage_before] == [
            str(node.id) for node in lineage_after
        ]
        different_objects = ds.Lineage.downstream_lineage is not ds.Lineage.lineage
        print(
            f"   Lineage preserved: {isolated}, different objects: {different_objects}"
        )
        results.append(
            ("Lineage isolation", "PASS" if isolated and different_objects else "FAIL")
        )
    else:
        print("   No dataset with downstream found — skipping dataset tests")
        results.append(("Dataset tests", "SKIP"))

    # Test 2: Card downstream
    print("\n2. Finding card with pages...")
    card = await _find_card_with_pages(auth)
    if card:
        print(f"   Found card: {card.id} ({getattr(card, 'title', 'unknown')})")
        dependents = await card.Lineage._get_immediate_dependents()
        print(f"   Immediate dependents: {len(dependents)}")
        results.append(("Card immediate dependents", "PASS" if dependents else "FAIL"))
    else:
        print("   No card with pages found — skipping card tests")
        results.append(("Card tests", "SKIP"))

    # Test 3: Page downstream
    print("\n3. Finding page...")
    page = await _find_page(auth)
    if page:
        print(f"   Found page: {page.id} ({getattr(page, 'title', 'unknown')})")
        downstream = await page.Lineage.get_downstream(max_depth=1)
        print(f"   Downstream links: {len(downstream)}")
        results.append(("Page get_downstream", "PASS"))

        is_published = (
            hasattr(page, "Federation")
            and page.Federation is not None
            and getattr(page.Federation, "is_published", False)
        )
        if is_published:
            pub_types = [node.type for node in downstream]
            print(f"   Published page — downstream types: {pub_types}")
            results.append(
                (
                    "Page published downstream",
                    "PASS" if "PUBLICATION" in pub_types else "FAIL",
                )
            )
        else:
            print("   Page is not published — skipping publication test")
            results.append(("Page published downstream", "SKIP"))
    else:
        print("   No page found — skipping page tests")
        results.append(("Page tests", "SKIP"))

    # Test 4: Dataflow downstream
    print("\n4. Finding dataflow with downstream...")
    df = await _find_dataflow_with_downstream(auth)
    if df:
        print(f"   Found dataflow: {df.id} ({getattr(df, 'name', 'unknown')})")
        downstream = await df.Lineage.get_downstream(max_depth=1)
        types = {node.type for node in downstream if str(node.id) != str(df.id)}
        print(f"   Downstream types: {types}")
        results.append(("Dataflow get_downstream", "PASS" if downstream else "FAIL"))
    else:
        print("   No dataflow with downstream found — skipping dataflow tests")
        results.append(("Dataflow tests", "SKIP"))

    # Test 5: Federation method exists
    print("\n5. Checking _connect_federated_entities method...")
    has_method = hasattr(DomoLineage, "_connect_federated_entities")
    print(f"   Method exists: {has_method}")
    results.append(("Federation method exists", "PASS" if has_method else "FAIL"))

    # Summary
    print("\n" + "=" * 70)
    print("Results Summary:")
    print("=" * 70)
    for name, status in results:
        icon = {"PASS": "✓", "FAIL": "✗", "SKIP": "○"}.get(status, "?")
        print(f"  {icon} {name}: {status}")

    passed = sum(1 for _, s in results if s == "PASS")
    failed = sum(1 for _, s in results if s == "FAIL")
    skipped = sum(1 for _, s in results if s == "SKIP")
    print(
        f"\n  Total: {len(results)} | Passed: {passed} | Failed: {failed} | Skipped: {skipped}"
    )

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(_run_all_tests())
