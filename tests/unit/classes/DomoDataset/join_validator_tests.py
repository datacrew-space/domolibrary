"""Tests for the join-validator module.

Tests the validation logic (overlap, distinctness, cardinality hints)
without making real API calls. The sampling function is faked.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from domolibrary.classes.DomoDataset.data_model_definition import (
    DataModelObject,
    DataModelRelationship,
    DataModelTemplate,
)
from domolibrary.classes.DomoDataset.join_validator import (
    JoinValidationResult,
    validate_relationships,
)


def _make_template(
    objects: dict[str, str] | None = None,
    relationships: list[DataModelRelationship] | None = None,
) -> DataModelTemplate:
    """Build a minimal template from object_name -> dataset_id mapping."""
    objects = objects or {}
    return DataModelTemplate(
        objects={
            name: DataModelObject(name=name, datasource_id=ds_id)
            for name, ds_id in objects.items()
        },
        relationships=relationships or [],
    )


class TestJoinValidationResult:
    def test_str_format_ok(self):
        rel = DataModelRelationship(
            left="Dim",
            right="Fact",
            cardinality="one_to_many",
            join_type="LEFT",
            primary=True,
            left_keys=["k"],
            right_keys=["k"],
        )
        r = JoinValidationResult(
            relationship=rel,
            left_object="Dim",
            right_object="Fact",
            left_column="k",
            right_column="k",
            left_sample_size=100,
            right_sample_size=100,
            left_distinct_count=100,
            right_distinct_count=50,
            overlap_count=50,
            overlap_ratio=1.0,
            left_duplicate_ratio=0.0,
            right_duplicate_ratio=0.5,
            suggested_one_side="left",
            is_valid=True,
        )
        s = str(r)
        assert "[OK]" in s
        assert "Dim.k -> Fact.k" in s
        assert "Overlap:" in s

    def test_str_format_warning(self):
        rel = DataModelRelationship(
            left="Dim",
            right="Fact",
            cardinality="one_to_many",
            join_type="LEFT",
            primary=True,
            left_keys=["k"],
            right_keys=["k"],
        )
        r = JoinValidationResult(
            relationship=rel,
            left_object="Dim",
            right_object="Fact",
            left_column="k",
            right_column="k",
            is_valid=False,
            warnings=["Zero overlap"],
        )
        s = str(r)
        assert "[WARNING]" in s
        assert "⚠ Zero overlap" in s


class TestValidateRelationships:
    @pytest.mark.asyncio
    async def test_good_join_high_overlap(self):
        """A valid join: dimension has unique values, fact has duplicates,
        high overlap."""
        template = _make_template(
            objects={"Dim": "ds-dim", "Fact": "ds-fact"},
            relationships=[
                DataModelRelationship(
                    left="Dim",
                    right="Fact",
                    cardinality="one_to_many",
                    join_type="LEFT",
                    primary=True,
                    left_keys=["key"],
                    right_keys=["key"],
                )
            ],
        )

        dim_values = [f"id_{i}" for i in range(100)]  # all unique
        fact_values = [f"id_{i % 50}" for i in range(100)]  # 50% duplicates

        with patch(
            "domolibrary.classes.DomoDataset.join_validator._sample_column"
        ) as mock:
            mock.side_effect = [dim_values, fact_values]
            results = await validate_relationships(auth=MagicMock(), template=template)

        assert len(results) == 1
        r = results[0]
        assert r.is_valid is True
        assert r.left_distinct_count == 100
        assert r.right_distinct_count == 50
        assert r.overlap_count == 50
        assert r.overlap_ratio == 1.0
        assert r.left_duplicate_ratio == 0.0
        assert r.right_duplicate_ratio == 0.5
        assert r.suggested_one_side == "left"

    @pytest.mark.asyncio
    async def test_zero_overlap_invalid(self):
        """Join keys that share no values → invalid."""
        template = _make_template(
            objects={"Dim": "ds-dim", "Fact": "ds-fact"},
            relationships=[
                DataModelRelationship(
                    left="Dim",
                    right="Fact",
                    cardinality="one_to_many",
                    join_type="LEFT",
                    primary=True,
                    left_keys=["key"],
                    right_keys=["key"],
                )
            ],
        )

        dim_values = [f"dim_{i}" for i in range(100)]
        fact_values = [f"fact_{i}" for i in range(100)]

        with patch(
            "domolibrary.classes.DomoDataset.join_validator._sample_column"
        ) as mock:
            mock.side_effect = [dim_values, fact_values]
            results = await validate_relationships(auth=MagicMock(), template=template)

        assert len(results) == 1
        r = results[0]
        assert r.is_valid is False
        assert r.overlap_count == 0
        assert any("Zero overlap" in w for w in r.warnings)

    @pytest.mark.asyncio
    async def test_low_overlap_warning(self):
        """Low overlap (< 50%) → warning + invalid."""
        template = _make_template(
            objects={"Dim": "ds-dim", "Fact": "ds-fact"},
            relationships=[
                DataModelRelationship(
                    left="Dim",
                    right="Fact",
                    cardinality="one_to_many",
                    join_type="LEFT",
                    primary=True,
                    left_keys=["key"],
                    right_keys=["key"],
                )
            ],
        )

        dim_values = [str(i) for i in range(100)]
        fact_values = [str(i) for i in range(200, 300)]  # 10% overlap

        with patch(
            "domolibrary.classes.DomoDataset.join_validator._sample_column"
        ) as mock:
            mock.side_effect = [dim_values, fact_values]
            results = await validate_relationships(auth=MagicMock(), template=template)

        r = results[0]
        assert r.overlap_count == 0  # no shared values
        assert r.is_valid is False

    @pytest.mark.asyncio
    async def test_wrong_cardinality_direction(self):
        """Left side has high duplicates in a one_to_many → warning."""
        template = _make_template(
            objects={"Dim": "ds-dim", "Fact": "ds-fact"},
            relationships=[
                DataModelRelationship(
                    left="Dim",
                    right="Fact",
                    cardinality="one_to_many",
                    join_type="LEFT",
                    primary=True,
                    left_keys=["key"],
                    right_keys=["key"],
                )
            ],
        )

        # Left has 80% duplicates, right has 0% — suggests left is actually the many side
        dim_values = [f"id_{i % 20}" for i in range(100)]
        fact_values = [f"id_{i}" for i in range(100)]

        with patch(
            "domolibrary.classes.DomoDataset.join_validator._sample_column"
        ) as mock:
            mock.side_effect = [dim_values, fact_values]
            results = await validate_relationships(auth=MagicMock(), template=template)

        r = results[0]
        assert r.left_duplicate_ratio == 0.8
        assert r.right_duplicate_ratio == 0.0
        assert r.suggested_one_side == "right"
        assert r.is_valid is False
        assert any("swap" in w.lower() for w in r.warnings)

    @pytest.mark.asyncio
    async def test_missing_keys(self):
        """Relationship with no join keys → invalid."""
        template = _make_template(
            objects={"Dim": "ds-dim", "Fact": "ds-fact"},
            relationships=[
                DataModelRelationship(
                    left="Dim",
                    right="Fact",
                    cardinality="one_to_many",
                    join_type="LEFT",
                    primary=True,
                    left_keys=[],
                    right_keys=[],
                )
            ],
        )

        results = await validate_relationships(auth=MagicMock(), template=template)

        r = results[0]
        assert r.is_valid is False
        assert any("Missing join key" in w for w in r.warnings)

    @pytest.mark.asyncio
    async def test_empty_sample(self):
        """Empty sample values → invalid."""
        template = _make_template(
            objects={"Dim": "ds-dim", "Fact": "ds-fact"},
            relationships=[
                DataModelRelationship(
                    left="Dim",
                    right="Fact",
                    cardinality="one_to_many",
                    join_type="LEFT",
                    primary=True,
                    left_keys=["key"],
                    right_keys=["key"],
                )
            ],
        )

        with patch(
            "domolibrary.classes.DomoDataset.join_validator._sample_column"
        ) as mock:
            mock.side_effect = [[], []]
            results = await validate_relationships(auth=MagicMock(), template=template)

        r = results[0]
        assert r.is_valid is False
        assert any("Empty sample" in w for w in r.warnings)

    @pytest.mark.asyncio
    async def test_multiple_relationships(self):
        """Multiple relationships are all validated."""
        template = _make_template(
            objects={"A": "ds-a", "B": "ds-b", "C": "ds-c"},
            relationships=[
                DataModelRelationship(
                    left="A",
                    right="B",
                    cardinality="one_to_many",
                    join_type="LEFT",
                    primary=True,
                    left_keys=["k1"],
                    right_keys=["k1"],
                ),
                DataModelRelationship(
                    left="C",
                    right="B",
                    cardinality="one_to_many",
                    join_type="LEFT",
                    primary=True,
                    left_keys=["k2"],
                    right_keys=["k2"],
                ),
            ],
        )

        with patch(
            "domolibrary.classes.DomoDataset.join_validator._sample_column"
        ) as mock:
            mock.side_effect = [
                ["a", "b", "c"],
                ["a", "b", "c", "a", "b"],
                ["x", "y", "z"],
                ["x", "y", "z", "x"],
            ]
            results = await validate_relationships(auth=MagicMock(), template=template)

        assert len(results) == 2
        assert results[0].left_object == "A"
        assert results[1].left_object == "C"
