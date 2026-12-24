"""Formulas manager for DomoDataset.

Provides access to beast mode (calculated field) templates that are
persisted on a dataset — i.e., beast modes saved to the dataset level
rather than defined on individual cards.

These dataset-level beast modes are referenced by their `calculation_xxx`
legacy ID in card definitions but their formula text and column references
live in the template API (/api/query/v1/functions/template/{id}).

Usage:
    await dataset.Formulas.get()
    dataset.Formulas.beast_modes                     # list[DomoBeastMode]
    dataset.Formulas.resolve_calculation_id("calculation_xxx")  # BeastModeTemplate | None
"""

from __future__ import annotations

__all__ = ["DomoDataset_FormulasManager"]

from dataclasses import dataclass, field

from ...base.entities import DomoSubEntity
from ...base.exceptions import DomoError
from ...client.context import RouteContext
from ...utils.logging.colored_logger import get_colored_logger
from ..DomoBeastMode.core import DomoBeastMode
from ..DomoBeastMode.manager import DomoBeastModes
from ..DomoBeastMode.template_definition import BeastModeTemplate

logger = get_colored_logger()


@dataclass
class DomoDataset_FormulasManager(DomoSubEntity):
    """Manager for beast modes persisted on a dataset.

    Provides typed access to dataset-level beast modes and
    resolution of calculation IDs used in card definitions.

    Usage:
        await dataset.Formulas.get()
        dataset.Formulas.beast_modes                     # list[DomoBeastMode]
        dataset.Formulas.resolve_calculation_id("calculation_xxx")
    """

    beast_modes: list[DomoBeastMode] = field(default_factory=list, repr=False)

    async def get(
        self,
        include_hidden: bool = False,
        is_resolve_domo_beast_mode_refs: bool = False,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoBeastMode]:
        """Fetch beast modes saved to this dataset.

        Retrieves the list of beast modes linked to this dataset,
        then optionally fetches each template definition.

        Args:
            include_hidden: Fetch template definitions with ?hidden=true
            is_resolve_domo_beast_mode_refs: Also resolve ``DOMO_BEAST_MODE(nnn)``
                references in expressions by fetching the referenced templates
            context: Optional RouteContext for request configuration

        Returns:
            List of DomoBeastMode instances with populated templates.
        """
        context = RouteContext.build_context(context=context, **context_kwargs)

        bm_manager = DomoBeastModes(auth=self.auth)
        self.beast_modes = await bm_manager.get_by_dataset(
            dataset_id=self.parent.id,
            context=context,
        )

        # Fetch template definitions for each beast mode
        if include_hidden or self.beast_modes:
            for bm in self.beast_modes:
                try:
                    await bm.Template.get(
                        include_hidden=include_hidden,
                        context=context,
                    )
                    # Resolve DOMO_BEAST_MODE refs if requested
                    if is_resolve_domo_beast_mode_refs and bm.Template.template:
                        await bm.Template.template.resolve_domo_beast_mode_refs(
                            auth=self.auth,
                            context=context,
                        )
                except DomoError as e:
                    # Skip templates that fail to load
                    await logger.warning(
                        f"beast mode template {bm.id} not loaded: {type(e).__name__}: {e}"
                    )

        return self.beast_modes

    def resolve_calculation_id(self, calculation_id: str) -> BeastModeTemplate | None:
        """Resolve a calculation_xxx ID to its template definition.

        Card definitions reference dataset-level beast modes by their
        legacyId (e.g., "calculation_c2779afb-052e-4534-a1aa-b6dd3de32982").
        This method looks up the template by that ID.

        Args:
            calculation_id: The calculation_xxx legacy ID

        Returns:
            BeastModeTemplate if found, None otherwise
        """
        for bm in self.beast_modes:
            if bm.Template and bm.Template.template:  # noqa: SIM102
                if bm.Template.template.legacy_id == calculation_id:
                    return bm.Template.template
        return None

    @property
    def formula_by_legacy_id(self) -> dict[str, BeastModeTemplate]:
        """Lookup dict of templates by their legacy calculation ID."""
        result: dict[str, BeastModeTemplate] = {}
        for bm in self.beast_modes:
            if bm.Template and bm.Template.template and bm.Template.template.legacy_id:
                result[bm.Template.template.legacy_id] = bm.Template.template
        return result
