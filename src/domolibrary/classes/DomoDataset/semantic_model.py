"""DomoSemanticModel - a Domo data model (semantic layer).

A semantic model (UI: "Data Model") is a ``data-model`` datasource: a
query-time join over N source datasets, defined by the ``model`` key of the
schema/indexed response (objects + relationships).

It is a SIBLING of DomoDatasetView, not a subclass: a dataset view's
definition lives in ``viewTemplate`` while a data model's lives in ``model``
— foundationally different formats. Both inherit dataset + lineage behavior
from DomoDataset_Default.
"""

from __future__ import annotations

__all__ = ["DomoSemanticModel", "DomoSemanticModels"]

from dataclasses import dataclass, field
from typing import Any, ClassVar

from ...auth.base import DomoAuth
from ...base.entities import DomoManager
from ...client.context import RouteContext
from ...routes.datacenter import core as datacenter_routes_core
from ...routes.dataset import dataset_views as dataset_routes_dataset_views
from ..subentity.lineage.base import register_lineage_type
from .dataset_default import DomoDataset_Default
from .manager_data_model import DomoSemanticModel_ModelManager


@register_lineage_type("DomoSemanticModel", lineage_type="DATA_SOURCE")
@dataclass
class DomoSemanticModel(DomoDataset_Default):
    """A Domo data model (semantic layer datasource).

    Joins multiple source datasets at query time. The tables and JOIN
    criteria are exposed via the composed ``Model`` manager:

        model = await DomoSemanticModel.get_by_id(auth=auth, dataset_id=...)
        await model.Model.get()
        model.Model.tables           # source-dataset tables
        model.Model.relationships    # JOIN criteria

    Upstream source datasets are available two ways: directly from the
    definition (``model.Model.source_dataset_ids``) and via the inherited
    Domo lineage API (``model.Lineage``).
    """

    entity_type: ClassVar[str] = "DATA_SOURCE"

    Model: DomoSemanticModel_ModelManager | None = field(default=None, repr=False)

    def __post_init__(self):
        super().__post_init__()
        self.Model = DomoSemanticModel_ModelManager.from_parent(parent=self)

    @staticmethod
    def _is_semantic_model(obj: dict[str, Any]) -> bool:
        """Check whether a datasource JSON represents a data model.

        Args:
            obj: Dataset/datasource metadata dictionary

        Returns:
            True if the datasource is a data model, False otherwise
        """
        candidates = [
            str(obj.get("displayType", "")).lower(),
            str(obj.get("dataProviderType", "")).lower(),
            str(obj.get("type", "")).lower(),
        ]
        return any("data-model" in c for c in candidates)

    @property
    def is_semantic_model(self) -> bool:
        """Whether this datasource is a data model."""
        return self._is_semantic_model(self.raw) if self.raw else False

    @property
    def display_url(self) -> str:
        return f"https://{self.auth.domo_instance}.domo.com/datamodels/{self.id}"

    @classmethod
    def from_dict(
        cls,
        auth: DomoAuth,
        obj: dict[str, Any],
        is_use_default_dataset_class: bool = True,
        new_cls=None,
        **kwargs,
    ) -> DomoSemanticModel:
        """Create a DomoSemanticModel from an API response dictionary."""
        return super().from_dict(
            auth=auth,
            obj=obj,
            is_use_default_dataset_class=True,
            new_cls=cls,
            **kwargs,
        )


@dataclass
class DomoSemanticModels(DomoManager):
    """Manager for searching and listing Domo semantic models (data models)."""

    auth: DomoAuth = field(repr=False)
    models: list[DomoSemanticModel] = field(default_factory=list)

    async def get(
        self,
        model_id: str,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoSemanticModel:
        """Retrieve a single semantic model by its datasource ID.

        Args:
            model_id: The data model datasource ID
            context: Optional RouteContext
            **context_kwargs: Additional context parameters

        Returns:
            A DomoSemanticModel instance.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        return await DomoSemanticModel.get_by_id(
            auth=self.auth,
            dataset_id=model_id,
            context=context,
        )

    async def search(
        self,
        maximum: int | None = None,
        last_updated_bucket: str | None = None,
        return_raw: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoSemanticModel]:
        """Search the instance for semantic models via the SEMANTIC_MODEL profile.

        Args:
            maximum: Maximum number of models to return
            last_updated_bucket: Optional ``last_updated`` dateBucket (e.g. "LAST_WEEK")
            return_raw: Return the raw search response
            context: Optional RouteContext
            **context_kwargs: Additional context parameters

        Returns:
            List of DomoSemanticModel objects.
        """

        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await datacenter_routes_core.search_semantic_models(
            auth=self.auth,
            maximum=maximum,
            last_updated_bucket=last_updated_bucket,
            return_raw=True,
            context=context,
        )

        if return_raw:
            return res

        self.models = [
            DomoSemanticModel.from_dict(auth=self.auth, obj=obj)
            for obj in (res.response or [])
        ]
        return self.models

    async def create(
        self,
        data_source_name: str,
        schema: dict,
        *,
        data_source_description: str | None = None,
        cloud_id: str = "domo",
        return_raw: bool = False,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> DomoSemanticModel:
        """Create a new data model on the Domo instance.

        Args:
            data_source_name: Model display name
            schema: Model definition: ``{"objects": {...}, "relationships": [...]}``
                (the shape produced by ``DataModelTemplate.to_schema()``)
            data_source_description: Optional model description
            cloud_id: Cloud engine ID (defaults to "domo")
            return_raw: Return the raw API response instead of a DomoSemanticModel
            context: Optional RouteContext
            **context_kwargs: Additional context parameters

        Returns:
            The newly created DomoSemanticModel, or the raw response if
            ``return_raw=True``.

        Note:
            The Domo API has a validation bug where non-primary relationships
            require a non-null ``alias`` but rejects all string values for it.
            Set ``primary=True`` on all relationships in the schema to work
            around this.
        """

        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await dataset_routes_dataset_views.create_semantic_model(
            auth=self.auth,
            data_source_name=data_source_name,
            schema=schema,
            data_source_description=data_source_description,
            cloud_id=cloud_id,
            context=context,
        )

        if return_raw:
            return res

        model_id = res.response.get("dataSourceId") or res.response.get("id")
        if not model_id:
            return res

        return await DomoSemanticModel.get_by_id(
            auth=self.auth,
            dataset_id=model_id,
            context=context,
        )
