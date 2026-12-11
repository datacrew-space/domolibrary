"""Tests for AI Readiness lineage auto-fill functionality.

Tests data models, report generation (with mocked lineage), and description generation.
"""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from domolibrary.base.exceptions import DomoError
from domolibrary.classes.DomoDataset.ai_readiness import (
    AI_Readiness_Column,
    DomoDataset_AI_Readiness,
)
from domolibrary.classes.DomoDataset.ai_readiness_lineage import (
    AIReadinessLineageReport,
    LineageEntityInfo,
    _categorize_links,
    _extract_entity_info,
    auto_fill_lineage_context,
    batch_populate_lineage,
    generate_lineage_report,
)

# ============================================================================
# LineageEntityInfo Tests
# ============================================================================


class TestLineageEntityInfo:
    """Tests for the LineageEntityInfo dataclass."""

    def test_to_dict(self):
        """Test converting LineageEntityInfo to dictionary."""
        info = LineageEntityInfo(
            id="ds-123",
            name="Sales Data",
            type="DATA_SOURCE",
            description="Monthly sales figures",
        )
        result = info.to_dict()

        assert result == {
            "id": "ds-123",
            "name": "Sales Data",
            "type": "DATA_SOURCE",
            "description": "Monthly sales figures",
        }

    def test_to_dict_no_description(self):
        """Test converting LineageEntityInfo with no description."""
        info = LineageEntityInfo(
            id="df-456",
            name="ETL Pipeline",
            type="DATAFLOW",
        )
        result = info.to_dict()

        assert result["description"] is None
        assert result["id"] == "df-456"
        assert result["name"] == "ETL Pipeline"

    def test_default_description_is_none(self):
        """Test that description defaults to None."""
        info = LineageEntityInfo(id="x", name="y", type="CARD")
        assert info.description is None


# ============================================================================
# AIReadinessLineageReport Tests
# ============================================================================


class TestAIReadinessLineageReport:
    """Tests for the AIReadinessLineageReport dataclass."""

    def _make_report(self, **overrides) -> AIReadinessLineageReport:
        """Helper to create a report with sensible defaults."""
        defaults = {
            "dataset_id": "ds-main",
            "dataset_name": "Main Dataset",
            "upstream_datasets": [
                LineageEntityInfo(id="ds-1", name="Source A", type="DATA_SOURCE"),
                LineageEntityInfo(id="ds-2", name="Source B", type="DATA_SOURCE"),
            ],
            "upstream_dataflows": [
                LineageEntityInfo(id="df-1", name="ETL X", type="DATAFLOW"),
            ],
            "downstream_cards": [
                LineageEntityInfo(id="c-1", name="Card 1", type="CARD"),
                LineageEntityInfo(id="c-2", name="Card 2", type="CARD"),
                LineageEntityInfo(id="c-3", name="Card 3", type="CARD"),
            ],
            "downstream_datasets": [
                LineageEntityInfo(id="ds-3", name="View Y", type="DATA_SOURCE"),
                LineageEntityInfo(id="ds-4", name="View Z", type="DATA_SOURCE"),
            ],
            "downstream_pages": [
                LineageEntityInfo(id="p-1", name="Dashboard A", type="PAGE"),
            ],
        }
        defaults.update(overrides)
        return AIReadinessLineageReport(**defaults)

    def test_to_dict(self):
        """Test converting report to dictionary."""
        report = self._make_report()
        result = report.to_dict()

        assert result["datasetId"] == "ds-main"
        assert result["datasetName"] == "Main Dataset"
        assert len(result["upstreamDatasets"]) == 2
        assert len(result["upstreamDataflows"]) == 1
        assert len(result["downstreamCards"]) == 3
        assert len(result["downstreamDatasets"]) == 2
        assert len(result["downstreamPages"]) == 1

    def test_to_description_with_upstream_and_downstream(self):
        """Test description generation with both upstream and downstream lineage."""
        report = self._make_report()
        desc = report.to_description()

        # Should mention upstream datasets
        assert "Source A" in desc
        assert "Source B" in desc
        # Should mention upstream dataflow
        assert "ETL X" in desc
        # Should mention downstream cards count
        assert "3 cards" in desc
        # Should mention downstream datasets
        assert "View Y" in desc
        assert "View Z" in desc
        # Should mention pages
        assert "1 page" in desc

    def test_to_description_no_upstream(self):
        """Test description when there are no upstream dependencies."""
        report = self._make_report(
            upstream_datasets=[],
            upstream_dataflows=[],
        )
        desc = report.to_description()

        assert "no upstream dependencies" in desc
        assert "feeds into" in desc

    def test_to_description_no_downstream(self):
        """Test description when there are no downstream dependents."""
        report = self._make_report(
            downstream_cards=[],
            downstream_datasets=[],
            downstream_pages=[],
        )
        desc = report.to_description()

        assert "no downstream dependents" in desc
        assert "sourced from" in desc

    def test_to_description_no_lineage_at_all(self):
        """Test description when there is no lineage."""
        report = self._make_report(
            upstream_datasets=[],
            upstream_dataflows=[],
            downstream_cards=[],
            downstream_datasets=[],
            downstream_pages=[],
        )
        desc = report.to_description()

        assert "no upstream dependencies" in desc
        assert "no downstream dependents" in desc

    def test_to_description_upstream_datasets_only(self):
        """Test description with only upstream datasets (no dataflows)."""
        report = self._make_report(upstream_dataflows=[])
        desc = report.to_description()

        assert "sourced from" in desc
        assert "Source A" in desc
        # Should not mention "via" since there are no dataflows
        assert "via" not in desc

    def test_to_description_upstream_dataflows_only(self):
        """Test description with only upstream dataflows (no datasets)."""
        report = self._make_report(upstream_datasets=[])
        desc = report.to_description()

        assert "sourced from" in desc
        assert "ETL X" in desc

    def test_to_description_many_upstream_datasets(self):
        """Test description truncates when more than 5 upstream datasets."""
        many_datasets = [
            LineageEntityInfo(id=f"ds-{i}", name=f"Source {i}", type="DATA_SOURCE")
            for i in range(8)
        ]
        report = self._make_report(upstream_datasets=many_datasets)
        desc = report.to_description()

        # Should show first 5 and "and 3 more"
        assert "and 3 more" in desc

    def test_to_description_many_downstream_datasets(self):
        """Test description truncates when more than 3 downstream datasets."""
        many_downstream = [
            LineageEntityInfo(id=f"ds-{i}", name=f"View {i}", type="DATA_SOURCE")
            for i in range(5)
        ]
        report = self._make_report(downstream_datasets=many_downstream)
        desc = report.to_description()

        # Should show first 3 and "and 2 more"
        assert "and 2 more" in desc

    def test_to_description_single_upstream_dataset(self):
        """Test description uses singular form for single upstream dataset."""
        report = self._make_report(
            upstream_datasets=[
                LineageEntityInfo(id="ds-1", name="Source A", type="DATA_SOURCE"),
            ],
            upstream_dataflows=[],
        )
        desc = report.to_description()

        # Singular form
        assert "dataset Source A" in desc
        assert "datasets" not in desc.split("dataset")[0]

    def test_to_description_ends_with_period(self):
        """Test that description always ends with a period."""
        report = self._make_report()
        desc = report.to_description()
        assert desc.endswith(".")


# ============================================================================
# _extract_entity_info Tests
# ============================================================================


class TestExtractEntityInfo:
    """Tests for the _extract_entity_info helper."""

    def test_extract_with_entity(self):
        """Test extracting info from a link with a hydrated entity."""

        @dataclass
        class MockLink:
            id: str = "ds-123"
            entity: object = None
            type: str = "DATA_SOURCE"

        @dataclass
        class MockEntity:
            name: str = "Sales Data"
            description: str = "Monthly sales"
            entity_type: str = "DATA_SOURCE"

        link = MockLink(entity=MockEntity())
        info = _extract_entity_info(link)

        assert info.id == "ds-123"
        assert info.name == "Sales Data"
        assert info.type == "DATA_SOURCE"
        assert info.description == "Monthly sales"

    def test_extract_without_entity(self):
        """Test extracting info from a link without entity (fetch failed)."""

        @dataclass
        class MockLink:
            id: str = "ds-456"
            entity: object = None
            type: str = "DATAFLOW"

        link = MockLink()
        info = _extract_entity_info(link)

        assert info.id == "ds-456"
        assert info.name == "ds-456"  # Falls back to ID
        assert info.type == "DATAFLOW"
        assert info.description is None

    def test_extract_entity_with_title_fallback(self):
        """Test extracting name when entity has 'title' instead of 'name'."""

        @dataclass
        class MockLink:
            id: str = "c-789"
            entity: object = None
            type: str = "CARD"

        @dataclass
        class MockEntity:
            name: str = ""
            title: str = "My Card"
            description: str = None
            entity_type: str = "CARD"

        link = MockLink(entity=MockEntity())
        info = _extract_entity_info(link)

        assert info.name == "My Card"


# ============================================================================
# _categorize_links Tests
# ============================================================================


class TestCategorizeLinks:
    """Tests for the _categorize_links helper."""

    def test_categorize_upstream_datasets(self):
        """Test categorizing upstream DATA_SOURCE links."""

        @dataclass
        class MockLink:
            id: str
            entity: object = None
            type: str = "DATA_SOURCE"

        links = [MockLink(id="ds-1"), MockLink(id="ds-2")]
        result = _categorize_links(links, [])

        assert len(result["upstream_datasets"]) == 2
        assert result["upstream_datasets"][0].id == "ds-1"

    def test_categorize_upstream_dataflows(self):
        """Test categorizing upstream DATAFLOW links."""

        @dataclass
        class MockLink:
            id: str
            entity: object = None
            type: str = "DATAFLOW"

        links = [MockLink(id="df-1")]
        result = _categorize_links(links, [])

        assert len(result["upstream_dataflows"]) == 1

    def test_categorize_downstream_cards(self):
        """Test categorizing downstream CARD links."""

        @dataclass
        class MockLink:
            id: str
            entity: object = None
            type: str = "CARD"

        links = [MockLink(id="c-1"), MockLink(id="c-2")]
        result = _categorize_links([], links)

        assert len(result["downstream_cards"]) == 2

    def test_categorize_downstream_pages(self):
        """Test categorizing downstream PAGE links."""

        @dataclass
        class MockLink:
            id: str
            entity: object = None
            type: str = "PAGE"

        links = [MockLink(id="p-1")]
        result = _categorize_links([], links)

        assert len(result["downstream_pages"]) == 1

    def test_categorize_empty(self):
        """Test categorizing with no links."""
        result = _categorize_links([], [])

        assert result["upstream_datasets"] == []
        assert result["upstream_dataflows"] == []
        assert result["downstream_cards"] == []
        assert result["downstream_datasets"] == []
        assert result["downstream_pages"] == []


# ============================================================================
# generate_lineage_report Tests (with mocked API)
# ============================================================================


class TestGenerateLineageReport:
    """Tests for generate_lineage_report with mocked lineage API.

    DomoDataset is imported inside the function body, so we patch it
    at the source module path: domolibrary.classes.DomoDataset.core.DomoDataset
    """

    @pytest.mark.asyncio
    async def test_generate_report_basic(self):
        """Test generating a lineage report with mocked upstream and downstream."""
        mock_upstream_response = MagicMock()
        mock_upstream_response.response = {
            "ds-source-1": {
                "id": "ds-source-1",
                "type": "DATA_SOURCE",
                "parents": [],
                "children": [],
            },
            "df-etl-1": {
                "id": "df-etl-1",
                "type": "DATAFLOW",
                "parents": [],
                "children": [],
            },
        }

        mock_downstream_response = MagicMock()
        mock_downstream_response.response = {
            "ds-main": {
                "id": "ds-main",
                "type": "DATA_SOURCE",
                "parents": [],
                "children": [
                    {"id": "c-1", "type": "CARD", "parents": [], "children": []},
                    {"id": "p-1", "type": "PAGE", "parents": [], "children": []},
                ],
            },
            "c-1": {
                "id": "c-1",
                "type": "CARD",
                "parents": [],
                "children": [],
            },
            "p-1": {
                "id": "p-1",
                "type": "PAGE",
                "parents": [],
                "children": [],
            },
        }

        mock_dataset = MagicMock()
        mock_dataset.name = "Main Dataset"
        mock_dataset.id = "ds-main"

        # Create mock links
        mock_ds_link = MagicMock()
        mock_ds_link.id = "ds-source-1"
        mock_ds_link.type = "DATA_SOURCE"
        mock_ds_link.entity = MagicMock()
        mock_ds_link.entity.name = "Source Dataset"
        mock_ds_link.entity.description = "Source data"

        mock_df_link = MagicMock()
        mock_df_link.id = "df-etl-1"
        mock_df_link.type = "DATAFLOW"
        mock_df_link.entity = MagicMock()
        mock_df_link.entity.name = "ETL Pipeline"
        mock_df_link.entity.description = None

        # For downstream: root link with dependents
        mock_root_link = MagicMock()
        mock_root_link.id = "ds-main"
        mock_root_link.type = "DATA_SOURCE"
        mock_root_link.dependents = []

        mock_card_link = MagicMock()
        mock_card_link.id = "c-1"
        mock_card_link.type = "CARD"
        mock_card_link.entity = MagicMock()
        mock_card_link.entity.name = "Sales Card"
        mock_card_link.entity.description = None

        mock_page_link = MagicMock()
        mock_page_link.id = "p-1"
        mock_page_link.type = "PAGE"
        mock_page_link.entity = MagicMock()
        mock_page_link.entity.name = "Sales Dashboard"
        mock_page_link.entity.description = None

        mock_root_link.dependents = [mock_card_link, mock_page_link]

        with (
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.datacenter_routes.get_lineage_upstream",
                new_callable=AsyncMock,
                side_effect=[mock_upstream_response, mock_downstream_response],
            ),
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.DomoDataset"
            ) as MockDataset,
        ):
            MockDataset.get_by_id = AsyncMock(return_value=mock_dataset)

            # Also need to mock the _get_lineage_link_class and link hydration
            # _get_lineage_link_class is imported inside the function body,
            # so we patch it at the source module
            # The real _fetch_upstream_lineage/_fetch_downstream_lineage build
            # their _hydrate_link(obj) coroutines eagerly (a list
            # comprehension, evaluated before gather_with_concurrency is
            # even called), so mocking gather_with_concurrency with a plain
            # canned return value still leaves those real coroutine objects
            # constructed-but-never-awaited once discarded — a genuine
            # "coroutine was never awaited" RuntimeWarning, not a production
            # bug. Closing whatever coroutines this mock is actually called
            # with avoids that.
            _gather_results = iter(
                [
                    [mock_ds_link, mock_df_link],  # upstream
                    [mock_root_link, mock_card_link, mock_page_link],  # downstream
                ]
            )

            async def _fake_gather_with_concurrency(*coros, **_kwargs):
                for coro in coros:
                    coro.close()
                return next(_gather_results)

            with (
                patch(
                    "domolibrary.classes.DomoDataset.ai_readiness_lineage._get_lineage_link_class"
                ) as mock_get_link_cls,
                patch(
                    "domolibrary.classes.DomoDataset.ai_readiness_lineage.dmce.gather_with_concurrency",
                    new_callable=AsyncMock,
                    side_effect=_fake_gather_with_concurrency,
                ),
            ):
                # Mock the link class
                mock_link_cls = MagicMock
                mock_get_link_cls.return_value = mock_link_cls

                # Need to mock auth
                mock_auth = MagicMock()
                mock_auth.domo_instance = "test"

                report = await generate_lineage_report(
                    auth=mock_auth,
                    dataset_id="ds-main",
                    max_depth=5,
                    include_downstream=True,
                )

                assert report.dataset_id == "ds-main"
                assert report.dataset_name == "Main Dataset"
                assert len(report.upstream_datasets) == 1
                assert report.upstream_datasets[0].name == "Source Dataset"
                assert len(report.upstream_dataflows) == 1
                assert report.upstream_dataflows[0].name == "ETL Pipeline"
                assert len(report.downstream_cards) == 1
                assert report.downstream_cards[0].name == "Sales Card"
                assert len(report.downstream_pages) == 1
                assert report.downstream_pages[0].name == "Sales Dashboard"

    @pytest.mark.asyncio
    async def test_generate_report_no_downstream(self):
        """Test generating a report without downstream lineage."""
        mock_upstream_response = MagicMock()
        mock_upstream_response.response = {}

        mock_dataset = MagicMock()
        mock_dataset.name = "Standalone Dataset"
        mock_dataset.id = "ds-standalone"

        with (
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.datacenter_routes.get_lineage_upstream",
                new_callable=AsyncMock,
                return_value=mock_upstream_response,
            ),
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.DomoDataset"
            ) as MockDataset,
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.dmce.gather_with_concurrency",
                new_callable=AsyncMock,
                return_value=[],
            ),
        ):
            MockDataset.get_by_id = AsyncMock(return_value=mock_dataset)

            mock_auth = MagicMock()
            mock_auth.domo_instance = "test"

            report = await generate_lineage_report(
                auth=mock_auth,
                dataset_id="ds-standalone",
                max_depth=5,
                include_downstream=False,
            )

            assert report.dataset_id == "ds-standalone"
            assert report.dataset_name == "Standalone Dataset"
            assert report.upstream_datasets == []
            assert report.upstream_dataflows == []
            assert report.downstream_cards == []
            assert report.downstream_datasets == []
            assert report.downstream_pages == []


# ============================================================================
# batch_populate_lineage Tests
# ============================================================================


class TestBatchPopulateLineage:
    """Tests for batch_populate_lineage with mocked API."""

    @pytest.mark.asyncio
    async def test_batch_populate(self):
        """Test batch populating lineage for multiple datasets."""
        mock_auth = MagicMock()
        mock_auth.domo_instance = "test"

        # Create mock reports
        report1 = AIReadinessLineageReport(
            dataset_id="ds-1",
            dataset_name="Dataset 1",
        )
        report2 = AIReadinessLineageReport(
            dataset_id="ds-2",
            dataset_name="Dataset 2",
        )

        with patch(
            "domolibrary.classes.DomoDataset.ai_readiness_lineage.generate_lineage_report",
            new_callable=AsyncMock,
            side_effect=[report1, report2],
        ):
            results = await batch_populate_lineage(
                auth=mock_auth,
                dataset_ids=["ds-1", "ds-2"],
                max_depth=3,
            )

            assert "ds-1" in results
            assert "ds-2" in results
            assert results["ds-1"].dataset_name == "Dataset 1"
            assert results["ds-2"].dataset_name == "Dataset 2"

    @pytest.mark.asyncio
    async def test_batch_populate_empty(self):
        """Test batch populating with empty list."""
        mock_auth = MagicMock()
        mock_auth.domo_instance = "test"

        with patch(
            "domolibrary.classes.DomoDataset.ai_readiness_lineage.dmce.gather_with_concurrency",
            new_callable=AsyncMock,
            return_value=[],
        ):
            results = await batch_populate_lineage(
                auth=mock_auth,
                dataset_ids=[],
            )

            assert results == {}


# ============================================================================
# auto_fill_lineage_context Tests
# ============================================================================


class TestAutoFillLineageContext:
    """Tests for auto_fill_lineage_context with mocked API.

    DomoDataset is imported inside the function body, so we patch it
    at the source module path: domolibrary.classes.DomoDataset.core.DomoDataset
    """

    @pytest.mark.asyncio
    async def test_auto_fill_creates_new_readiness(self):
        """Test auto-fill when AI Readiness doesn't exist yet."""
        mock_auth = MagicMock()
        mock_auth.domo_instance = "test"

        mock_dataset = MagicMock()
        mock_dataset.name = "Test Dataset"
        mock_dataset.id = "ds-test"
        mock_dataset.auth = mock_auth

        mock_ai_readiness = MagicMock(spec=DomoDataset_AI_Readiness)
        mock_ai_readiness.parent = mock_dataset
        mock_ai_readiness.description = None
        mock_ai_readiness.columns = []
        mock_ai_readiness.get = AsyncMock(
            side_effect=DomoError(
                message="Not found", entity_id="ds-test", parent_class="DomoDataset"
            )
        )
        mock_ai_readiness.create = AsyncMock(return_value=mock_ai_readiness)

        mock_dataset.AI_Readiness = mock_ai_readiness

        mock_report = AIReadinessLineageReport(
            dataset_id="ds-test",
            dataset_name="Test Dataset",
            upstream_datasets=[
                LineageEntityInfo(id="ds-src", name="Source", type="DATA_SOURCE"),
            ],
        )

        with (
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.generate_lineage_report",
                new_callable=AsyncMock,
                return_value=mock_report,
            ),
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.DomoDataset"
            ) as MockDataset,
        ):
            MockDataset.get_by_id = AsyncMock(return_value=mock_dataset)

            await auto_fill_lineage_context(
                auth=mock_auth,
                dataset_id="ds-test",
                max_depth=5,
            )

            # Should have called create since get failed
            mock_ai_readiness.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_auto_fill_updates_existing_readiness(self):
        """Test auto-fill when AI Readiness already exists."""
        mock_auth = MagicMock()
        mock_auth.domo_instance = "test"

        mock_dataset = MagicMock()
        mock_dataset.name = "Test Dataset"
        mock_dataset.id = "ds-test"
        mock_dataset.auth = mock_auth

        mock_ai_readiness = MagicMock(spec=DomoDataset_AI_Readiness)
        mock_ai_readiness.parent = mock_dataset
        mock_ai_readiness.description = "Existing description"
        mock_ai_readiness.columns = [
            AI_Readiness_Column(name="col1", description=""),
            AI_Readiness_Column(name="col2", description="already set"),
        ]
        mock_ai_readiness.get = AsyncMock(return_value=mock_ai_readiness)
        mock_ai_readiness.update = AsyncMock(return_value=mock_ai_readiness)

        mock_dataset.AI_Readiness = mock_ai_readiness

        mock_report = AIReadinessLineageReport(
            dataset_id="ds-test",
            dataset_name="Test Dataset",
            upstream_datasets=[
                LineageEntityInfo(id="ds-src", name="Source DS", type="DATA_SOURCE"),
            ],
        )

        with (
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.generate_lineage_report",
                new_callable=AsyncMock,
                return_value=mock_report,
            ),
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.DomoDataset"
            ) as MockDataset,
        ):
            MockDataset.get_by_id = AsyncMock(return_value=mock_dataset)

            await auto_fill_lineage_context(
                auth=mock_auth,
                dataset_id="ds-test",
                max_depth=5,
            )

            # Should have called update (not create)
            mock_ai_readiness.update.assert_called_once()
            # The description should include lineage context
            update_call = mock_ai_readiness.update.call_args
            desc_arg = update_call.kwargs.get("description") or update_call[1].get(
                "description"
            )
            assert "Lineage Context:" in desc_arg


# ============================================================================
# DomoDataset_AI_Readiness.populate_from_lineage Tests
# ============================================================================


class TestPopulateFromLineage:
    """Tests for the populate_from_lineage convenience method.

    The generate_lineage_report import is done inside the method body,
    so we patch it at the source: domolibrary.classes.DomoDataset.ai_readiness_lineage.generate_lineage_report
    """

    @pytest.mark.asyncio
    async def test_populate_from_lineage(self):
        """Test the populate_from_lineage method on DomoDataset_AI_Readiness."""
        mock_auth = MagicMock()
        mock_auth.domo_instance = "test"

        mock_dataset = MagicMock()
        mock_dataset.auth = mock_auth
        mock_dataset.id = "ds-test"

        ai_readiness = DomoDataset_AI_Readiness.from_parent(parent=mock_dataset)
        ai_readiness.description = "Original description"
        ai_readiness.columns = [
            AI_Readiness_Column(name="col1", description=""),
        ]

        mock_report = AIReadinessLineageReport(
            dataset_id="ds-test",
            dataset_name="Test Dataset",
            upstream_datasets=[
                LineageEntityInfo(id="ds-src", name="Source DS", type="DATA_SOURCE"),
            ],
        )

        with (
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.generate_lineage_report",
                new_callable=AsyncMock,
                return_value=mock_report,
            ),
            patch.object(
                ai_readiness,
                "update",
                new_callable=AsyncMock,
                return_value=ai_readiness,
            ),
        ):
            result = await ai_readiness.populate_from_lineage(max_depth=3)

            # Should return self
            assert result is ai_readiness
            # Should have called update
            ai_readiness.update.assert_called_once()

    @pytest.mark.asyncio
    async def test_populate_from_lineage_no_existing_description(self):
        """Test populate_from_lineage when description is None."""
        mock_auth = MagicMock()
        mock_auth.domo_instance = "test"

        mock_dataset = MagicMock()
        mock_dataset.auth = mock_auth
        mock_dataset.id = "ds-test"

        ai_readiness = DomoDataset_AI_Readiness.from_parent(parent=mock_dataset)
        ai_readiness.description = None
        ai_readiness.columns = []

        mock_report = AIReadinessLineageReport(
            dataset_id="ds-test",
            dataset_name="Test Dataset",
            upstream_datasets=[
                LineageEntityInfo(id="ds-src", name="Source DS", type="DATA_SOURCE"),
            ],
        )

        with (
            patch(
                "domolibrary.classes.DomoDataset.ai_readiness_lineage.generate_lineage_report",
                new_callable=AsyncMock,
                return_value=mock_report,
            ),
            patch.object(
                ai_readiness,
                "update",
                new_callable=AsyncMock,
                return_value=ai_readiness,
            ),
        ):
            await ai_readiness.populate_from_lineage(max_depth=5)

            # The update should have been called with just the lineage description
            update_call = ai_readiness.update.call_args
            desc_arg = update_call.kwargs.get("description") or update_call[1].get(
                "description"
            )
            # No "Original description" prefix since description was None
            assert "Lineage Context:" not in desc_arg or desc_arg.startswith(
                "This dataset"
            )
