"""AI Readiness subentity for DomoDataset"""

from __future__ import annotations

__all__ = [
    "AI_Readiness_Column",
    "DomoDataset_AI_Readiness",
]

from dataclasses import dataclass, field
from typing import Any

import httpx

from ...base.base import DomoBase
from ...base.entities import DomoSubEntity
from ...client.context import RouteContext
from ...routes import ai as ai_routes


@dataclass
class AI_Readiness_Column(DomoBase):
    """Represents a column in the AI Readiness data dictionary."""

    name: str
    description: str = ""
    synonyms: list[str] = field(default_factory=list)
    subType: str = ""
    agentEnabled: bool = False
    beastmodeId: str = ""
    defaultAggregation: str = ""

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> AI_Readiness_Column:
        """Create an AI_Readiness_Column from a dictionary."""
        # subType may be a string or {type, defaultAggregation} dict from the API
        raw_sub = obj.get("subType", "")
        if isinstance(raw_sub, dict):
            sub_type = raw_sub.get("type") or ""
            default_aggregation = raw_sub.get("defaultAggregation") or ""
        else:
            sub_type = raw_sub or ""
            default_aggregation = obj.get("defaultAggregation") or ""
        return cls(
            name=obj.get("name", ""),
            description=obj.get("description", ""),
            synonyms=obj.get("synonyms", []),
            subType=sub_type,
            agentEnabled=obj.get("agentEnabled", False),
            beastmodeId=obj.get("beastmodeId", ""),
            defaultAggregation=default_aggregation,
        )


@dataclass
class DomoDataset_AI_Readiness(DomoSubEntity):
    """AI Readiness subentity for managing dataset AI readiness data dictionary."""

    dictionary_id: str | None = None
    dictionary_name: str | None = None
    description: str | None = None
    unit_of_analysis: str = ""
    columns: list[AI_Readiness_Column] = field(default_factory=list)

    @classmethod
    def from_parent(cls, parent):
        """Create an AI Readiness instance from a parent dataset."""
        return cls(parent=parent)

    async def get(
        self,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> dict | DomoDataset_AI_Readiness:
        """Get the AI readiness data dictionary for the dataset.

        Args:
            session: Optional httpx session for connection reuse
            debug_api: Enable API debugging
            return_raw: Return raw API response instead of parsed object
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            Dictionary with AI readiness data if return_raw=True,
            otherwise returns self with populated fields
        """
        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await ai_routes.get_dataset_ai_readiness(
            auth=self.parent.auth,
            dataset_id=self.parent.id,
            context=context,
        )

        if return_raw:
            return res.response

        # API returns [{dataDictionary: {...}, dataDictionaryWarnings: [...]}]
        raw = res.response
        if isinstance(raw, list) and raw:
            data = raw[0].get("dataDictionary", {})
        elif isinstance(raw, dict):
            data = raw
        else:
            data = {}

        self.dictionary_id = data.get("id")
        self.dictionary_name = data.get("name")
        self.description = data.get("description")
        self.unit_of_analysis = data.get("unitOfAnalysis", "")
        self.columns = [
            AI_Readiness_Column.from_dict(col) for col in data.get("columns", [])
        ]

        return self

    async def create(
        self,
        dictionary_name: str,
        description: str | None = None,
        columns: list[dict | AI_Readiness_Column] | None = None,
        unit_of_analysis: str = "",
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> dict | DomoDataset_AI_Readiness:
        """Create an AI readiness data dictionary for the dataset.

        Args:
            dictionary_name: Name of the data dictionary
            description: Optional description
            columns: Optional list of column dictionaries or AI_Readiness_Column objects
            unit_of_analysis: Unit of analysis for the dictionary
            session: Optional httpx session for connection reuse
            debug_api: Enable API debugging
            return_raw: Return raw API response instead of parsed object
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            Dictionary with created AI readiness data if return_raw=True,
            otherwise returns self with populated fields
        """
        # Convert columns to dict format if needed
        columns_dict = None
        if columns:
            columns_dict = [
                col.to_dict() if isinstance(col, AI_Readiness_Column) else col
                for col in columns
            ]

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await ai_routes.create_dataset_ai_readiness(
            auth=self.parent.auth,
            dataset_id=self.parent.id,
            dictionary_name=dictionary_name,
            description=description,
            columns=columns_dict,
            context=context,
        )

        if return_raw:
            return res.response

        # Refresh from API
        return await self.get(context=context, return_raw=False)

    async def update(
        self,
        dictionary_id: str | None = None,
        dictionary_name: str | None = None,
        description: str | None = None,
        columns: list[dict | AI_Readiness_Column] | None = None,
        body: dict | None = None,
        session: httpx.AsyncClient | None = None,
        debug_api: bool = False,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> dict | DomoDataset_AI_Readiness:
        """Update the AI readiness data dictionary for the dataset.

        Args:
            dictionary_id: ID of the dictionary (required if not in body)
            dictionary_name: Updated name
            description: Updated description
            columns: Updated list of column dictionaries or AI_Readiness_Column objects
            body: Optional full body dictionary (overrides other parameters)
            session: Optional httpx session for connection reuse
            debug_api: Enable API debugging
            return_raw: Return raw API response instead of parsed object
            context: Optional RouteContext for API call configuration
            **context_kwargs: Additional context parameters

        Returns:
            Dictionary with updated AI readiness data if return_raw=True,
            otherwise returns self with populated fields
        """
        # Convert columns to dict format if needed
        columns_dict = None
        if columns:
            columns_dict = [
                col.to_dict() if isinstance(col, AI_Readiness_Column) else col
                for col in columns
            ]

        # Use existing dictionary_id if not provided
        dict_id = dictionary_id or self.dictionary_id

        context = RouteContext.build_context(
            context=context,
            session=session,
            debug_api=debug_api,
            **context_kwargs,
        )

        res = await ai_routes.update_dataset_ai_readiness(
            auth=self.parent.auth,
            dataset_id=self.parent.id,
            dictionary_id=dict_id,
            dictionary_name=dictionary_name,
            description=description,
            columns=columns_dict,
            body=body,
            context=context,
        )

        if return_raw:
            return res.response

        # Refresh from API
        return await self.get(context=context, return_raw=False)

    def to_dict(self) -> dict:
        """Convert to dictionary format."""
        return {
            "id": self.dictionary_id,
            "datasetId": self.parent.id,
            "name": self.dictionary_name,
            "description": self.description,
            "unitOfAnalysis": self.unit_of_analysis,
            "columns": [col.to_dict() for col in self.columns],
        }

    async def populate_from_lineage(
        self,
        max_depth: int = 5,
        *,
        context: RouteContext | None = None,
    ) -> DomoDataset_AI_Readiness:
        """Auto-fill AI Readiness context based on dataset lineage.

        Generates a lineage report for the parent dataset, then updates
        this AI Readiness assessment's description with lineage context
        and annotates column descriptions where possible.

        Args:
            max_depth: Maximum lineage depth for upstream traversal (default: 5)
            context: Optional RouteContext for API call configuration

        Returns:
            self with updated description and column annotations
        """
        from .ai_readiness_lineage import generate_lineage_report

        report = await generate_lineage_report(
            auth=self.parent.auth,
            dataset_id=self.parent.id,
            max_depth=max_depth,
            include_downstream=True,
            context=context,
        )

        lineage_description = report.to_description()

        # Append lineage context to existing description
        if self.description:
            updated_description = (
                f"{self.description}\n\nLineage Context: {lineage_description}"
            )
        else:
            updated_description = lineage_description

        # Annotate column descriptions where possible
        columns = self.columns
        for col in columns:
            if not col.description and report.upstream_datasets:
                primary_source = report.upstream_datasets[0].name
                col.description = f"Source column from {primary_source}"

        # Persist via API
        await self.update(
            description=updated_description,
            columns=columns,
            context=context,
        )

        return self

    @classmethod
    def from_dict(
        cls,
        data: dict,
        parent=None,
        parent_id: str | None = None,
        auth=None,
    ) -> DomoDataset_AI_Readiness:
        """Create a DomoDataset_AI_Readiness from a dictionary."""
        if not parent and (not parent_id or not auth):
            raise ValueError("Must provide either parent or (parent_id and auth)")

        # Create a minimal parent if needed (for standalone creation)
        if not parent:
            from ...classes.DomoDataset.core import DomoDataset

            parent = DomoDataset(
                id=parent_id or data.get("datasetId", ""),
                auth=auth,
                raw={},
            )

        instance = cls.from_parent(parent=parent)
        instance.dictionary_id = data.get("id")
        instance.dictionary_name = data.get("name")
        instance.description = data.get("description")
        instance.unit_of_analysis = data.get("unitOfAnalysis", "")
        instance.columns = [
            AI_Readiness_Column.from_dict(col) for col in data.get("columns", [])
        ]

        return instance
