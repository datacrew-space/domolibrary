"""Core DomoCard classes"""

__all__ = [
    "DomoCard",
]

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ...auth import DomoAuth
from ...client.context import RouteContext
from .card_default import DomoCard_Default


@dataclass
class DomoCard(DomoCard_Default, force_register=True):
    """DomoCard factory class that uses composition for federated support"""

    @classmethod
    async def create(
        cls,
        auth: DomoAuth,
        chart_type: str,
        dataset_id: str,
        title: str,
        *,
        measure_column: str | None = None,
        aggregation: str = "SUM",
        measure_formula: dict[str, Any] | None = None,
        measure_beastmode: dict[str, Any] | None = None,
        dimension_column: str | None = None,
        series_column: str | None = None,
        filters: list[Any] | None = None,
        order_by: list[Any] | None = None,
        overrides: dict[str, Any] | None = None,
        description: str | None = None,
        definition: dict[str, Any] | None = None,
        return_raw: bool = False,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> "DomoCard":
        """Create a new KPI card and return the hydrated [`DomoCard`][].

        This is the high-level entry point that ties the ``kpi_builder`` write
        side to the ``create_card`` route. It builds the card definition from
        the supplied chart parameters (or accepts a pre-built ``definition``),
        binds it to ``dataset_id``, and returns a fully-loaded card.

        Passing the builder output straight through is deliberately safe: this
        method sends the *inner* definition to the route, so callers never have
        to unwrap the ``{"definition": ...}`` envelope themselves.

        Args:
            auth: DomoAuth instance.
            chart_type: Friendly chart-type name (e.g. ``"bar"``,
                ``"single_value"``). See
                ``kpi_builder.get_registered_card_types()``.
            dataset_id: The dataSourceId to bind the card to.
            title: Card title.
            measure_column: VALUE column (aggregated numeric measure).
            aggregation: Aggregation applied to ``measure_column``.
            dimension_column: ITEM / primary groupBy column.
            series_column: Optional SERIES / secondary grouping column.
            filters: Optional filters (raw dicts or ``Filter`` instances).
            order_by: Optional sorts (raw dicts or ``SortColumn`` instances).
            overrides: Chart overrides (``title_x``, ``title_y``, ``footer``).
            description: Optional card description.
            definition: Escape hatch — a pre-built *inner* definition dict
                (from ``KpiDefinition.definition`` or
                ``build_kpi_card_definition(...)["definition"]``). When given,
                the chart-parameter args are ignored.
            return_raw: Return the raw create response instead of a DomoCard.
            context: Optional RouteContext.

        Returns:
            The created card, hydrated via [`get_by_id`][domolibrary.classes.DomoCard.card_default.DomoCard_Default.get_by_id] (or the raw
            response when ``return_raw`` is True).

        Raises:
            CardApiError: If the create call fails.
            ValueError: If the create response has no resolvable card id.
        """
        # create + hydrate reuse one pooled session automatically via auth-level
        # connection reuse (RouteContext.reuse_session, default on) — no explicit
        # session handling needed. Lazy import avoids a route<->class cycle.
        from ...routes import card as card_routes
        from .kpi_builder import build_kpi_card_definition

        if definition is None:
            envelope = build_kpi_card_definition(
                chart_type,
                dataset_id=dataset_id,
                title=title,
                measure_column=measure_column,
                aggregation=aggregation,
                measure_formula=measure_formula,
                measure_beastmode=measure_beastmode,
                dimension_column=dimension_column,
                series_column=series_column,
                filters=filters or [],
                order_by=order_by or [],
                overrides=overrides or {},
                description=description,
            )
            definition = envelope["definition"]

        res = await card_routes.create_card(
            auth=auth,
            definition=definition,
            dataset_id=dataset_id,
            context=context,
        )

        if return_raw:
            return res

        body = res.response if isinstance(res.response, dict) else {}
        card_id = body.get("id") or body.get("cardId") or body.get("urn")
        if not card_id:
            raise ValueError(
                f"create_card response did not contain a card id: {res.response!r}"
            )

        return await cls.get_by_id(auth=auth, card_id=str(card_id), context=context)

    async def delete(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> Any:
        """Delete this card."""
        from ...routes import card as card_routes

        context = RouteContext.build_context(context=context, **context_kwargs)
        return await card_routes.delete_card(
            auth=self.auth, card_id=str(self.id), context=context
        )

    @classmethod
    def from_dict(
        cls,
        auth: DomoAuth,
        obj: dict,
        owners: list[Any] | None = None,
        pages: list[Any] | None = None,
        is_published: bool = False,
        parent_auth_retrieval_fn: Callable | None = None,
        parent_auth: DomoAuth | None = None,
        **kwargs,
    ) -> "DomoCard":
        """Convert API response dictionary to DomoCard instance.

        For federated cards, use composition via card.Federation helper.
        """

        # Build the card instance
        card = cls(
            auth=auth,
            id=obj.get("id"),
            raw=obj,
            title=obj.get("title"),
            description=obj.get("description"),
            type=obj.get("type"),
            urn=obj.get("urn"),
            certification=obj.get("certification"),
            chart_type=obj.get("metadata", {}).get("chartType"),
            badge_type=obj.get("metadata", {}).get("chartType"),
            dataset_id=(
                obj.get("datasources", [])[0].get("dataSourceId")
                if obj.get("datasources")
                else None
            ),
            _init_owners=owners or [],
            pages=pages or [],
            datastore_id=obj.get("domoapp", {}).get("id"),
        )

        # Enable federation support if card is federated
        if card.is_federated:
            card.enable_federation_support()

        return card
