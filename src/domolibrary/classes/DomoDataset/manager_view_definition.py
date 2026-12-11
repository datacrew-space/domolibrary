"""View definition manager for DomoDatasetView.

Provides access to the view's column mapping, source datasets,
and join structure via the composition pattern
(view.Definition.get(), view.Definition.used_columns_by_dataset, etc.).
"""

from __future__ import annotations

__all__ = ["DomoDatasetView_DefinitionManager"]

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ...base.entities import DomoSubEntity
from ...client.context import RouteContext
from ...routes.dataset import core as dataset_routes_core
from ...routes.dataset import dataset_views as dataset_routes_dataset_views
from ..subentity.column_relationship import ColumnRelationship
from .view_definition import ViewDefinition, build_view_put_schema

if TYPE_CHECKING:
    from .view import DomoDatasetView


@dataclass
class DomoDatasetView_DefinitionManager(DomoSubEntity):
    """Manager for a dataset view's definition.

    Provides typed access to:
    - ViewDefinition with column mappings, source datasets, and joins
    - Convenience properties: used_columns_by_dataset, used_columns, source_dataset_ids

    Usage:
        await view.Definition.get()
        view.Definition.view_def                   # ViewDefinition
        view.Definition.used_columns_by_dataset    # dict[str, set[str]]
        view.Definition.used_columns               # set[str]
        view.Definition.source_dataset_ids         # set[str]
    """

    parent: DomoDatasetView = field(repr=False, default=None)

    view_def: ViewDefinition | None = field(default=None, repr=False)
    raw: dict | None = field(default=None, repr=False)

    async def get(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> ViewDefinition:
        """Fetch the view definition for this dataset view.

        Populates self.view_def with a typed ViewDefinition (and self.raw with
        the raw schema/indexed response, used to build a PUT payload).

        Returns:
            ViewDefinition instance with typed access to all definition data.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await dataset_routes_dataset_views.get_dataset_view_schema_indexed(
            auth=self.auth,
            dataset_id=self.parent.id,
            context=context,
        )

        if res.is_success:
            self.raw = res.response
            self.view_def = ViewDefinition.from_dict(res.response)

        return self.view_def

    async def build_put_schema(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> dict:
        """Build a PUT-ready ``schema`` from the loaded definition.

        Resolves ``tableAliases`` (source-dataset display name -> id) by fetching
        each source dataset, then normalizes the read response with
        ``build_view_put_schema``. Call ``get()`` first.
        """
        if self.raw is None:
            raise ValueError(
                "Call `await view.Definition.get()` before build_put_schema()"
            )

        context = RouteContext.build_context(context=context, **context_kwargs)

        select_body = self.raw["viewTemplate"]["select"]["selectBody"]
        source_ids = [select_body["fromItem"]["name"].strip("`")]
        source_ids += [
            j["rightItem"]["name"].strip("`") for j in select_body.get("joins", [])
        ]

        table_aliases: dict[str, str] = {}
        for ds_id in source_ids:
            meta = await dataset_routes_core.get_dataset_by_id(
                auth=self.auth, dataset_id=ds_id, return_raw=True, context=context
            )
            table_aliases[meta.response.get("name")] = ds_id

        return build_view_put_schema(self.raw, table_aliases)

    async def update(
        self,
        schema: dict | None = None,
        data_source_name: str | None = None,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ):
        """Update this view's definition (PUT /api/query/v1/views/{id}).

        Args:
            schema: The view schema payload (tables + viewTemplate + tableAliases).
                If omitted, it is built from the loaded definition via
                ``build_put_schema()`` (call ``get()`` first) — this performs an
                idempotent re-save of the current definition.
            data_source_name: Optional view display name.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        if schema is None:
            schema = await self.build_put_schema(context=context)

        return await dataset_routes_dataset_views.update_view(
            auth=self.auth,
            view_id=self.parent.id,
            schema=schema,
            data_source_name=data_source_name,
            context=context,
        )

    @property
    def used_columns_by_dataset(self) -> dict[str, set[str]]:
        """Map of dataset_id -> set of source column names. Empty if not loaded."""
        if not self.view_def:
            return {}
        return self.view_def.used_columns_by_dataset

    @property
    def used_columns(self) -> set[str]:
        """All source columns used by this view. Empty if not loaded."""
        if not self.view_def:
            return set()
        return self.view_def.used_columns

    @property
    def source_dataset_ids(self) -> set[str]:
        """Source dataset IDs this view depends on. Empty if not loaded."""
        if not self.view_def:
            return set()
        return self.view_def.source_dataset_ids

    @property
    def available_columns(self) -> list[str]:
        """All available column names in the view's output. Empty if not loaded."""
        if not self.view_def:
            return []
        return self.view_def.available_columns

    @property
    def column_relationships(self) -> set[ColumnRelationship]:
        """Column-level lineage edges for this view. Empty if not loaded."""
        if not self.view_def:
            return set()
        return self.view_def.column_relationships
