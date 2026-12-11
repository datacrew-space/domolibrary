"""BeastModes manager for DomoCard.

Provides access to beast mode (calculated field) templates associated with a card.
"""

from __future__ import annotations

__all__ = ["DomoCard_BeastModesManager"]

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ...base.entities import DomoSubEntity
from ...client.context import RouteContext

if TYPE_CHECKING:
    from ..DomoBeastMode.core import DomoBeastMode

# Lazy import to break the circular dependency:
#   DomoBeastMode.core → DomoCard.kpi_definition → DomoCard.__init__
#   → card_default → manager_beastmodes → DomoBeastMode.core
# DomoBeastMode and DomoBeastModes are imported inside get() at call time.
# from __future__ import annotations (PEP 563) makes all annotations lazy
# strings, so list[DomoBeastMode] in the class body is never evaluated at
# import time — no circular import is triggered.


@dataclass
class DomoCard_BeastModesManager(DomoSubEntity):
    """Manager for beast modes associated with a DomoCard.

    Provides typed access to all beast modes linked to a card.

    Usage:
        bms = await card.BeastModes.get()
        card.BeastModes.beast_modes   # list[DomoBeastMode]
    """

    beast_modes: list[DomoBeastMode] = field(default_factory=list, repr=False)

    async def get(
        self,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> list[DomoBeastMode]:
        """Fetch beast modes linked to this card.

        Delegates to DomoBeastModes.get_by_card and caches the result.

        Args:
            context: Optional RouteContext for request configuration
            **context_kwargs: Additional context parameters

        Returns:
            List of DomoBeastMode instances linked to this card
        """
        from ..DomoBeastMode.manager import DomoBeastModes

        self.beast_modes = await DomoBeastModes(auth=self.parent.auth).get_by_card(
            card_id=self.parent.id,
            context=context,
            **context_kwargs,
        )
        return self.beast_modes
