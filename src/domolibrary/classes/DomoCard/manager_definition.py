"""KPI definition manager for DomoCard.

Provides access to the card's kpi definition — column mappings, filters,
beast modes, and dataset schema — via the composition pattern
(card.Definition.get(), card.Definition.used_columns, etc.).
"""

from __future__ import annotations

__all__ = ["DomoCard_DefinitionManager"]

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ...base.entities import DomoSubEntity
from ...base.exceptions import DomoError
from ...client.context import RouteContext
from ...routes import card as card_routes
from ...utils.logging.colored_logger import get_colored_logger
from .kpi_definition import KpiDefinition

if TYPE_CHECKING:
    from .card_default import DomoCard_Default

logger = get_colored_logger()


@dataclass
class DomoCard_DefinitionManager(DomoSubEntity):
    """Manager for a card's kpi definition.

    Provides typed access to:
    - KpiDefinition with subscriptions, formulas, and column schema
    - Convenience properties: used_columns, available_columns, unused_columns

    Usage:
        await card.Definition.get()
        card.Definition.kpi                    # KpiDefinition
        card.Definition.used_columns           # set[str]
        card.Definition.available_columns      # list[str]
        card.Definition.kpi.main.columns       # list[ColumnMapping]
        card.Definition.kpi.formula_by_id      # dict[str, Formula]

    With dataset beast mode resolution:
        await card.Definition.get(is_resolve_dataset_beastmodes=True)
        # Now formula_by_id includes dataset-level beast modes
        # and filter/group_by columns resolve calculation_xxx IDs
    """

    parent: DomoCard_Default = field(repr=False, default=None)

    kpi: KpiDefinition | None = field(default=None, repr=False)

    async def get(
        self,
        is_resolve_dataset_beastmodes: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> KpiDefinition:
        """Fetch the kpi definition for this card.

        Populates self.kpi with a typed KpiDefinition.

        Args:
            is_resolve_dataset_beastmodes: If True, also fetch the card's
                datasets and resolve any ``calculation_xxx`` formula IDs
                that reference dataset-level beast modes. This ensures
                ``formula_by_id`` and ``used_columns`` correctly resolve
                beast modes saved to the dataset (not on the card itself).
            context: Optional RouteContext for request configuration

        Returns:
            KpiDefinition instance with typed access to all definition data.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        res = await card_routes.get_kpi_definition(
            auth=self.auth,
            card_id=self.parent.id,
            context=context,
        )

        if res.is_success:
            self.kpi = KpiDefinition.from_dict(res.response)

        if is_resolve_dataset_beastmodes and self.kpi:
            await self._resolve_dataset_beastmodes(context=context)

        return self.kpi

    async def _resolve_dataset_beastmodes(
        self,
        context: RouteContext | None = None,
    ) -> None:
        """Resolve dataset-level beast modes referenced by this card.

        Card definitions only include card-level beast modes. Dataset-level
        beast modes are referenced by their ``calculation_xxx`` legacy ID
        but their formula text lives in the template API. This method
        fetches the card's datasets, loads their beast modes, and merges
        unresolved formulas into the kpi definition.

        Also resolves ``DOMO_BEAST_MODE(nnn)`` references in all formula
        expressions (both card-level and dataset-level).
        """
        try:
            datasets = await self.parent.Datasets.get(context=context)
        except DomoError as e:
            await logger.warning(
                f"datasets of card {self.parent.id} not loaded: {type(e).__name__}: {e}"
            )
            return

        for ds in datasets:
            try:
                await ds.Formulas.get(
                    include_hidden=True,
                    is_resolve_domo_beast_mode_refs=True,
                    context=context,
                )
                self.kpi.resolve_unresolved_formulas(ds.Formulas)
            except DomoError as e:
                await logger.warning(
                    f"formulas of dataset {ds.id} not loaded: {type(e).__name__}: {e}"
                )

        # Resolve DOMO_BEAST_MODE(nnn) refs in all formulas (card + dataset)
        await self.kpi.resolve_domo_beast_mode_refs(
            auth=self.auth,
            context=context,
        )

    @property
    def used_columns(self) -> set[str]:
        """Columns used by this card. Empty if definition not loaded."""
        if not self.kpi:
            return set()
        return self.kpi.used_columns

    @property
    def available_columns(self) -> list[str]:
        """All available columns from the dataset schema. Empty if not loaded."""
        if not self.kpi:
            return []
        return self.kpi.available_columns

    @property
    def unused_columns(self) -> set[str]:
        """Dataset columns NOT used by this card. Empty if not loaded."""
        if not self.kpi:
            return set()
        return self.kpi.unused_columns
