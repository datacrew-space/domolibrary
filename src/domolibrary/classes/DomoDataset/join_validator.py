"""Validate data-model relationship JOIN keys by sampling real data.

For each relationship in a ``DataModelTemplate``, queries the underlying
source datasets for the join-key columns and checks:

1. **Overlap** — do the sampled values from the left key appear in the
   right key (and vice versa)?  Low overlap signals a wrong column choice.
2. **Distinctness** — are the values unique on the assumed "one" side?
   Duplicates on the dimension side signal a wrong cardinality direction.
3. **Cardinality hint** — compares duplicate ratios to suggest which side
   is the dimension (one) and which is the fact (many).

Usage::

    results = await model.Model.validate_relationships(context=ctx)
    for r in results:
        if not r.is_valid:
            print(f"  WARNING: {r.relationship.left} -> {r.relationship.right}: {r.warnings}")
"""

from __future__ import annotations

__all__ = ["JoinValidationResult", "validate_relationships"]

from dataclasses import dataclass, field
from typing import Any

from ...auth.base import DomoAuth
from ...client.context import RouteContext
from ...routes.dataset.query import query_dataset_private
from .data_model_definition import DataModelRelationship, DataModelTemplate


@dataclass
class JoinValidationResult:
    """Result of validating a single relationship's join keys.

    Attributes:
        relationship: The relationship that was validated.
        left_object: Name of the left object.
        right_object: Name of the right object.
        left_column: Join key column on the left side.
        right_column: Join key column on the right side.
        left_sample_size: Number of values sampled from the left side.
        right_sample_size: Number of values sampled from the right side.
        left_distinct_count: Number of distinct values in the left sample.
        right_distinct_count: Number of distinct values in the right sample.
        overlap_count: Number of distinct values that appear on both sides.
        overlap_ratio: overlap_count / min(left_distinct, right_distinct).
        left_duplicate_ratio: Fraction of left sample that are duplicates.
        right_duplicate_ratio: Fraction of right sample that are duplicates.
        suggested_one_side: "left" or "right" — which side looks like the
            dimension (one) side based on distinctness.
        is_valid: True if the join appears correct (good overlap, no
            cardinality red flags).
        warnings: Human-readable warning messages.
    """

    relationship: DataModelRelationship
    left_object: str = ""
    right_object: str = ""
    left_column: str = ""
    right_column: str = ""
    left_sample_size: int = 0
    right_sample_size: int = 0
    left_distinct_count: int = 0
    right_distinct_count: int = 0
    overlap_count: int = 0
    overlap_ratio: float = 0.0
    left_duplicate_ratio: float = 0.0
    right_duplicate_ratio: float = 0.0
    suggested_one_side: str | None = None
    is_valid: bool = True
    warnings: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        status = "OK" if self.is_valid else "WARNING"
        lines = [
            f"[{status}] {self.left_object}.{self.left_column}"
            f" -> {self.right_object}.{self.right_column}",
            f"  Samples:     L={self.left_sample_size} R={self.right_sample_size}",
            f"  Distinct:    L={self.left_distinct_count} R={self.right_distinct_count}",
            f"  Overlap:     {self.overlap_count} values ({self.overlap_ratio:.0%})",
            f"  Dup ratio:   L={self.left_duplicate_ratio:.0%}"
            f" R={self.right_duplicate_ratio:.0%}",
        ]
        if self.suggested_one_side:
            lines.append(f"  Suggested one-side: {self.suggested_one_side}")
        for w in self.warnings:
            lines.append(f"  ⚠ {w}")
        return "\n".join(lines)


async def _sample_column(
    auth: DomoAuth,
    dataset_id: str,
    column: str,
    sample_size: int = 100,
    *,
    context: RouteContext | None = None,
) -> list[Any]:
    """Query a dataset for up to ``sample_size`` values from a single column."""
    sql = f'SELECT "{column}" FROM table'
    res = await query_dataset_private(
        auth=auth,
        dataset_id=dataset_id,
        sql=sql,
        maximum=sample_size,
        limit=sample_size,
        context=context,
    )
    rows = res.response if isinstance(res.response, list) else []
    # Each row is a dict {column: value}
    return [row.get(column) for row in rows if row.get(column) is not None]


async def validate_relationships(
    auth: DomoAuth,
    template: DataModelTemplate,
    *,
    sample_size: int = 100,
    context: RouteContext | None = None,
    **context_kwargs,
) -> list[JoinValidationResult]:
    """Validate all relationships in a data model by sampling real data.

    For each relationship, samples ``sample_size`` values from each join-key
    column on both sides, then checks overlap and distinctness.

    Args:
        auth: DomoAuth instance for the Domo instance.
        template: The data model template to validate.
        sample_size: Number of rows to sample per join key (default 100).
        context: Optional RouteContext.
        **context_kwargs: Additional context parameters.

    Returns:
        List of JoinValidationResult, one per relationship.
    """
    context = RouteContext.build_context(context=context, **context_kwargs)
    results: list[JoinValidationResult] = []

    ds_by_obj = template.datasource_id_by_object

    for rel in template.relationships:
        result = JoinValidationResult(
            relationship=rel,
            left_object=rel.left,
            right_object=rel.right,
            left_column=rel.left_keys[0] if rel.left_keys else "",
            right_column=rel.right_keys[0] if rel.right_keys else "",
        )

        if not rel.left_keys or not rel.right_keys:
            result.warnings.append("Missing join key columns")
            result.is_valid = False
            results.append(result)
            continue

        left_ds = ds_by_obj.get(rel.left)
        right_ds = ds_by_obj.get(rel.right)

        if not left_ds or not right_ds:
            result.warnings.append(
                f"Could not resolve dataset IDs for objects"
                f" (left={left_ds}, right={right_ds})"
            )
            result.is_valid = False
            results.append(result)
            continue

        # Sample values from both sides
        left_values = await _sample_column(
            auth, left_ds, rel.left_keys[0], sample_size, context=context
        )
        right_values = await _sample_column(
            auth, right_ds, rel.right_keys[0], sample_size, context=context
        )

        result.left_sample_size = len(left_values)
        result.right_sample_size = len(right_values)

        if not left_values or not right_values:
            result.warnings.append(
                f"Empty sample (left={len(left_values)}, right={len(right_values)})"
            )
            result.is_valid = False
            results.append(result)
            continue

        left_set = set(left_values)
        right_set = set(right_values)
        result.left_distinct_count = len(left_set)
        result.right_distinct_count = len(right_set)

        # Overlap
        overlap = left_set & right_set
        result.overlap_count = len(overlap)
        min_distinct = min(len(left_set), len(right_set))
        result.overlap_ratio = len(overlap) / min_distinct if min_distinct > 0 else 0.0

        # Duplicate ratios
        result.left_duplicate_ratio = (
            1.0 - len(left_set) / len(left_values) if left_values else 0.0
        )
        result.right_duplicate_ratio = (
            1.0 - len(right_set) / len(right_values) if right_values else 0.0
        )

        # Suggest one-side based on distinctness
        if result.left_duplicate_ratio < result.right_duplicate_ratio:
            result.suggested_one_side = "left"
        elif result.right_duplicate_ratio < result.left_duplicate_ratio:
            result.suggested_one_side = "right"
        else:
            result.suggested_one_side = None

        # Warnings
        if result.overlap_ratio < 0.5:
            result.is_valid = False
            result.warnings.append(
                f"Low overlap ({result.overlap_ratio:.0%}) — join keys"
                f" may not match. Check column selection."
            )

        if result.overlap_count == 0:
            result.is_valid = False
            result.warnings.append(
                "Zero overlap — these columns likely don't share values."
                " The join will produce no rows."
            )

        # Check cardinality direction
        # For one_to_many, the "one" side (left) should have low duplicates
        if rel.cardinality == "one_to_many" and result.left_duplicate_ratio > 0.5:
            result.warnings.append(
                f"Left side has {result.left_duplicate_ratio:.0%}"
                f" duplicates — expected low for 'one' side of"
                f" one_to_many. Consider swapping the join direction."
            )
            if result.suggested_one_side == "right":
                result.is_valid = False

        results.append(result)

    return results
