"""AI Readiness lineage auto-fill for DomoDataset.

Provides lineage-aware auto-population of AI Readiness assessments by tracing
upstream and downstream dependencies and generating human-readable context
descriptions.

Data Models:
    LineageEntityInfo: Summary of a lineage entity for AI Readiness
    AIReadinessLineageReport: Complete lineage report for an AI Readiness assessment

Core Functions:
    generate_lineage_report: Trace upstream and downstream lineage for a dataset
    auto_fill_lineage_context: Auto-fill AI Readiness context based on lineage
    batch_populate_lineage: Populate lineage for multiple datasets in parallel
"""

from __future__ import annotations

__all__ = [
    "AIReadinessLineageReport",
    "LineageEntityInfo",
    "auto_fill_lineage_context",
    "batch_populate_lineage",
    "generate_lineage_report",
]

from dataclasses import dataclass, field
from typing import Any

import httpx

from ...auth import DomoAuth
from ...base.exceptions import DomoError
from ...client.context import RouteContext
from ...routes import datacenter as datacenter_routes
from ...utils import chunk_execution as dmce
from ...utils.logging import get_colored_logger
from .ai_readiness import DomoDataset_AI_Readiness

logger = get_colored_logger()


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


@dataclass
class LineageEntityInfo:
    """Summary of a lineage entity for AI Readiness.

    Attributes:
        id: Entity identifier
        name: Display name of the entity
        type: Entity type string (DATA_SOURCE, DATAFLOW, CARD, PAGE)
        description: Optional description of the entity
    """

    id: str
    name: str
    type: str
    description: str | None = None

    def to_dict(self) -> dict:
        """Convert to dictionary format."""
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "description": self.description,
        }


def _extract_entity_info(link: Any) -> LineageEntityInfo | None:
    """Extract a LineageEntityInfo from a DomoLineage_Link.

    Tries to get name and description from the hydrated entity.
    Falls back to ID-based info if entity fetch failed.

    Args:
        link: A DomoLineage_Link instance (may or may not have .entity populated)

    Returns:
        LineageEntityInfo or None if the link cannot be processed
    """
    entity = getattr(link, "entity", None)
    link_id = str(getattr(link, "id", ""))
    link_type = getattr(link, "type", "")

    if entity is not None:
        name = (
            getattr(entity, "name", None)
            or getattr(entity, "title", None)
            or getattr(entity, "display_name", None)
            or link_id
        )
        description = getattr(entity, "description", None)
    else:
        name = link_id
        description = None

    return LineageEntityInfo(
        id=link_id,
        name=str(name),
        type=link_type,
        description=description,
    )


@dataclass
class AIReadinessLineageReport:
    """Complete lineage report for an AI Readiness assessment.

    Attributes:
        dataset_id: ID of the dataset this report is for
        dataset_name: Display name of the dataset
        upstream_datasets: Source datasets that feed into this dataset
        upstream_dataflows: Dataflows that produce this dataset
        downstream_cards: Cards that depend on this dataset
        downstream_datasets: Downstream datasets (e.g., views) that depend on this dataset
        downstream_pages: Pages that contain cards using this dataset
    """

    dataset_id: str
    dataset_name: str

    upstream_datasets: list[LineageEntityInfo] = field(default_factory=list)
    upstream_dataflows: list[LineageEntityInfo] = field(default_factory=list)

    downstream_cards: list[LineageEntityInfo] = field(default_factory=list)
    downstream_datasets: list[LineageEntityInfo] = field(default_factory=list)
    downstream_pages: list[LineageEntityInfo] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary format."""
        return {
            "datasetId": self.dataset_id,
            "datasetName": self.dataset_name,
            "upstreamDatasets": [e.to_dict() for e in self.upstream_datasets],
            "upstreamDataflows": [e.to_dict() for e in self.upstream_dataflows],
            "downstreamCards": [e.to_dict() for e in self.downstream_cards],
            "downstreamDatasets": [e.to_dict() for e in self.downstream_datasets],
            "downstreamPages": [e.to_dict() for e in self.downstream_pages],
        }

    def to_description(self) -> str:  # noqa: C901
        """Generate a natural language description for AI Readiness context field.

        Produces a human-readable paragraph summarizing the dataset's lineage,
        suitable for use as the AI Readiness description field.

        Returns:
            A paragraph describing the dataset's lineage context
        """
        parts: list[str] = []

        # --- Upstream context ---
        if self.upstream_datasets or self.upstream_dataflows:
            upstream_parts: list[str] = []

            if self.upstream_datasets:
                ds_names = [ds.name for ds in self.upstream_datasets[:5]]
                ds_label = ", ".join(ds_names)
                if len(self.upstream_datasets) > 5:
                    ds_label += f" and {len(self.upstream_datasets) - 5} more"
                upstream_parts.append(
                    f"dataset{'s' if len(self.upstream_datasets) > 1 else ''} {ds_label}"
                )

            if self.upstream_dataflows:
                df_names = [df.name for df in self.upstream_dataflows[:5]]
                df_label = ", ".join(df_names)
                if len(self.upstream_dataflows) > 5:
                    df_label += f" and {len(self.upstream_dataflows) - 5} more"
                upstream_parts.append(
                    f"dataflow{'s' if len(self.upstream_dataflows) > 1 else ''} {df_label}"
                )

            if len(upstream_parts) == 1:
                parts.append(f"This dataset is sourced from {upstream_parts[0]}")
            elif len(upstream_parts) == 2:
                parts.append(
                    f"This dataset is sourced from {upstream_parts[0]} via {upstream_parts[1]}"
                )
        else:
            parts.append("This dataset has no upstream dependencies")

        # --- Downstream context ---
        downstream_parts: list[str] = []

        if self.downstream_cards:
            card_count = len(self.downstream_cards)
            downstream_parts.append(f"{card_count} card{'s' if card_count > 1 else ''}")

        if self.downstream_datasets:
            ds_count = len(self.downstream_datasets)
            ds_names = [ds.name for ds in self.downstream_datasets[:3]]
            ds_label = ", ".join(ds_names)
            if ds_count > 3:
                ds_label += f" and {ds_count - 3} more"
            downstream_parts.append(
                f"{ds_count} downstream dataset{'s' if ds_count > 1 else ''} including {ds_label}"
            )

        if self.downstream_pages:
            page_count = len(self.downstream_pages)
            downstream_parts.append(f"{page_count} page{'s' if page_count > 1 else ''}")

        if downstream_parts:
            parts.append(f"and feeds into {' and '.join(downstream_parts)}")
        else:
            if parts[-1] != "This dataset has no upstream dependencies":
                parts.append("and has no downstream dependents")
            else:
                parts.append("and has no downstream dependents")

        return ". ".join(parts) + "."


# ---------------------------------------------------------------------------
# Core Functions
# ---------------------------------------------------------------------------


async def _fetch_upstream_lineage(
    auth: DomoAuth,
    dataset_id: str,
    max_depth: int,
    context: RouteContext | None,
) -> list[Any]:
    """Fetch upstream lineage links for a dataset.

    Args:
        auth: Authentication object
        dataset_id: ID of the dataset
        max_depth: Maximum lineage traversal depth
        context: Optional route context

    Returns:
        List of DomoLineage_Link objects for upstream entities
    """
    from ..subentity.lineage.lineage_link import (
        DomoLineage_Link,
        _get_lineage_link_class,
    )

    ctx = RouteContext.build_context(context=context)

    res = await datacenter_routes.get_lineage_upstream(
        auth=auth,
        entity_type="DATA_SOURCE",
        entity_id=dataset_id,
        max_depth=max_depth,
        traverse_up=True,
        traverse_down=False,
        context=ctx,
    )

    async def _hydrate_link(obj: dict) -> DomoLineage_Link | None:
        """Hydrate a lineage link with its entity, handling errors gracefully."""
        link_cls = _get_lineage_link_class(obj["type"])
        link = link_cls.from_dict(lineage_api_obj=obj, auth=auth)
        try:
            link.entity = await link.get_entity(context=ctx)
        except (DomoError, httpx.HTTPStatusError) as e:
            await logger.warning(
                f"Failed to load entity for {obj['type']} {obj['id']}: {e}"
            )
        return link

    links = await dmce.gather_with_concurrency(
        *[
            _hydrate_link(obj)
            for key, obj in res.response.items()
            if str(obj.get("id", "")) != str(dataset_id)
        ],
        n=10,
    )

    return [link for link in links if link is not None]


async def _fetch_downstream_lineage(
    auth: DomoAuth,
    dataset_id: str,
    context: RouteContext | None,
) -> list[Any]:
    """Fetch downstream lineage links for a dataset.

    Uses DomoLineage.get_downstream() when available, falling back to
    a direct API call if the lineage class cannot be resolved.

    Args:
        auth: Authentication object
        dataset_id: ID of the dataset
        context: Optional route context

    Returns:
        List of DomoLineage_Link objects for downstream entities
    """
    from ..subentity.lineage import DomoLineage
    from .core import DomoDataset

    ctx = RouteContext.build_context(context=context)

    # Create a minimal dataset reference for lineage
    dataset = DomoDataset(id=dataset_id, auth=auth)

    # Try using the lineage class's get_downstream() method
    try:
        lineage = DomoLineage.from_parent(parent=dataset, auth=auth)
        downstream_links = await lineage.get_downstream(max_depth=1, context=ctx)
        return downstream_links  # noqa: RET504
    except (ValueError, TypeError):
        pass  # Fall through to direct API call

    # Fallback: direct API call (original implementation)
    from ..subentity.lineage.lineage_link import (
        DomoLineage_Link,
        _get_lineage_link_class,
    )

    res = await datacenter_routes.get_lineage_upstream(
        auth=auth,
        entity_type="DATA_SOURCE",
        entity_id=dataset_id,
        max_depth=1,
        traverse_up=False,
        traverse_down=True,
        context=ctx,
    )

    async def _hydrate_link(obj: dict) -> DomoLineage_Link | None:
        """Hydrate a lineage link with its entity, handling errors gracefully."""
        link_cls = _get_lineage_link_class(obj["type"])
        link = link_cls.from_dict(lineage_api_obj=obj, auth=auth)
        try:
            link.entity = await link.get_entity(context=ctx)
        except (DomoError, httpx.HTTPStatusError) as e:
            await logger.warning(
                f"Failed to load entity for {obj['type']} {obj['id']}: {e}"
            )
        return link

    # Collect all nodes from the response
    all_nodes = []
    for key, node_data in res.response.items():  # noqa: B007
        if isinstance(node_data, dict) and "id" in node_data and "type" in node_data:
            all_nodes.append(node_data)

    links = await dmce.gather_with_concurrency(
        *[_hydrate_link(obj) for obj in all_nodes],
        n=10,
    )

    # Find the root dataset node and return its dependents
    root_link = next(
        (
            link
            for link in links
            if link is not None
            and str(link.id) == str(dataset_id)
            and link.type == "DATA_SOURCE"
        ),
        None,
    )

    if root_link is not None and hasattr(root_link, "dependents"):
        return root_link.dependents

    # Fallback: return all non-root links
    return [
        link for link in links if link is not None and str(link.id) != str(dataset_id)
    ]


def _categorize_links(
    upstream_links: list[Any],
    downstream_links: list[Any],
) -> dict[str, list[LineageEntityInfo]]:
    """Categorize lineage links into upstream/downstream groups by entity type.

    Args:
        upstream_links: Upstream DomoLineage_Link objects
        downstream_links: Downstream DomoLineage_Link objects

    Returns:
        Dict with keys: upstream_datasets, upstream_dataflows,
        downstream_cards, downstream_datasets, downstream_pages
    """
    result: dict[str, list[LineageEntityInfo]] = {
        "upstream_datasets": [],
        "upstream_dataflows": [],
        "downstream_cards": [],
        "downstream_datasets": [],
        "downstream_pages": [],
    }

    # Categorize upstream
    for link in upstream_links:
        info = _extract_entity_info(link)
        if info is None:
            continue
        link_type = info.type
        if link_type in ("DATA_SOURCE", "DATASET"):
            result["upstream_datasets"].append(info)
        elif link_type == "DATAFLOW":
            result["upstream_dataflows"].append(info)

    # Categorize downstream
    for link in downstream_links:
        info = _extract_entity_info(link)
        if info is None:
            continue
        link_type = info.type
        if link_type == "CARD":
            result["downstream_cards"].append(info)
        elif link_type in ("DATA_SOURCE", "DATASET"):
            result["downstream_datasets"].append(info)
        elif link_type == "PAGE":
            result["downstream_pages"].append(info)

    return result


async def generate_lineage_report(
    auth: DomoAuth,
    dataset_id: str,
    max_depth: int = 5,
    include_downstream: bool = True,
    *,
    context: RouteContext | None = None,
) -> AIReadinessLineageReport:
    """Trace upstream and downstream lineage for a dataset.

    1. Fetch the dataset metadata for name
    2. Get upstream lineage (source datasets and dataflows)
    3. Get downstream lineage (dependent cards, datasets, pages)
    4. Return structured report

    Args:
        auth: Authentication object
        dataset_id: ID of the dataset to trace
        max_depth: Maximum lineage depth for upstream traversal (default: 5)
        include_downstream: Whether to include downstream dependents (default: True)
        context: Optional RouteContext for API call configuration

    Returns:
        AIReadinessLineageReport with categorized lineage information
    """
    from .core import DomoDataset

    # Fetch dataset to get the name
    try:
        dataset = await DomoDataset.get_by_id(
            auth=auth,
            dataset_id=dataset_id,
            is_get_account=False,
            context=context,
        )
        dataset_name = dataset.name or dataset_id
    except (DomoError, httpx.HTTPStatusError) as e:
        await logger.warning(
            f"Failed to fetch dataset {dataset_id} for lineage report: {e}"
        )
        dataset_name = dataset_id

    # Fetch upstream lineage
    upstream_links = await _fetch_upstream_lineage(
        auth=auth,
        dataset_id=dataset_id,
        max_depth=max_depth,
        context=context,
    )

    # Fetch downstream lineage (if requested)
    downstream_links: list[Any] = []
    if include_downstream:
        downstream_links = await _fetch_downstream_lineage(
            auth=auth,
            dataset_id=dataset_id,
            context=context,
        )

    # Categorize links
    categorized = _categorize_links(upstream_links, downstream_links)

    return AIReadinessLineageReport(
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        upstream_datasets=categorized["upstream_datasets"],
        upstream_dataflows=categorized["upstream_dataflows"],
        downstream_cards=categorized["downstream_cards"],
        downstream_datasets=categorized["downstream_datasets"],
        downstream_pages=categorized["downstream_pages"],
    )


async def auto_fill_lineage_context(
    auth: DomoAuth,
    dataset_id: str,
    max_depth: int = 5,
    *,
    context: RouteContext | None = None,
) -> DomoDataset_AI_Readiness:
    """Auto-fill AI Readiness context based on lineage.

    1. Generate lineage report
    2. Get or create AI Readiness assessment
    3. Update the description field with lineage context
    4. Update column descriptions where possible (e.g., mark columns as
       "upstream from {dataset_name}")
    5. Return the updated AI Readiness object

    Args:
        auth: Authentication object
        dataset_id: ID of the dataset
        max_depth: Maximum lineage depth for upstream traversal (default: 5)
        context: Optional RouteContext for API call configuration

    Returns:
        Updated DomoDataset_AI_Readiness with lineage context populated
    """
    from .core import DomoDataset

    # Step 1: Generate lineage report
    report = await generate_lineage_report(
        auth=auth,
        dataset_id=dataset_id,
        max_depth=max_depth,
        include_downstream=True,
        context=context,
    )

    # Step 2: Fetch the dataset and get/create AI Readiness
    dataset = await DomoDataset.get_by_id(
        auth=auth,
        dataset_id=dataset_id,
        is_get_account=False,
        context=context,
    )

    ai_readiness = dataset.AI_Readiness
    if ai_readiness is None:
        # Shouldn't happen since __post_init__ creates it, but be safe
        ai_readiness = DomoDataset_AI_Readiness.from_parent(parent=dataset)

    # Try to get existing AI readiness; if not found, create one
    try:
        await ai_readiness.get(context=context)
    except (DomoError, httpx.HTTPStatusError):
        await ai_readiness.create(
            dictionary_name=dataset.name or dataset_id,
            description=report.to_description(),
            context=context,
        )
        return ai_readiness

    # Step 3: Update the description field with lineage context
    lineage_description = report.to_description()

    # If there's an existing description, append lineage context
    if ai_readiness.description:
        updated_description = (
            f"{ai_readiness.description}\n\nLineage Context: {lineage_description}"
        )
    else:
        updated_description = lineage_description

    # Step 4: Update column descriptions where possible
    # Mark columns from upstream datasets
    columns = ai_readiness.columns
    for col in columns:
        if not col.description and report.upstream_datasets:
            # Use the first upstream dataset name as context
            primary_source = report.upstream_datasets[0].name
            col.description = f"Source column from {primary_source}"

    # Step 5: Update via API
    await ai_readiness.update(
        description=updated_description,
        columns=columns,
        context=context,
    )

    return ai_readiness


async def batch_populate_lineage(
    auth: DomoAuth,
    dataset_ids: list[str],
    max_depth: int = 5,
    *,
    context: RouteContext | None = None,
) -> dict[str, AIReadinessLineageReport]:
    """Populate lineage for multiple datasets in parallel.

    Uses gather_with_concurrency for efficient batch processing.
    Returns dict mapping dataset_id to lineage report.

    Args:
        auth: Authentication object
        dataset_ids: List of dataset IDs to process
        max_depth: Maximum lineage depth for upstream traversal (default: 5)
        context: Optional RouteContext for API call configuration

    Returns:
        Dictionary mapping dataset_id to AIReadinessLineageReport
    """
    results = await dmce.gather_with_concurrency(
        *[
            generate_lineage_report(
                auth=auth,
                dataset_id=dataset_id,
                max_depth=max_depth,
                include_downstream=True,
                context=context,
            )
            for dataset_id in dataset_ids
        ],
        n=5,
    )

    return {report.dataset_id: report for report in results}
