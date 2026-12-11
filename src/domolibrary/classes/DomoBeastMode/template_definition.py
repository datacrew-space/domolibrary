"""Typed classes for Domo beast mode template definitions.

Models the /api/query/v1/functions/template/{id} API response
as structured dataclasses with `from_dict` classmethods.

Structure:
    BeastModeTemplate
    ├── id: int                           # numeric template ID
    ├── name: str                         # display name
    ├── expression: str                   # SQL formula
    ├── legacy_id: str                    # calculation_xxx ID used in card definitions
    ├── status: str                       # e.g., "VALID"
    ├── data_type: str | None             # e.g., "DECIMAL", "STRING", "LONG"
    ├── column_positions: list[ColumnRef] # columns referenced in the expression
    ├── non_aggregated_columns: list[str] # columns used without aggregation
    ├── locked: bool
    ├── hidden: bool
    ├── variable: bool
    ├── aggregated: bool
    ├── links: list[dict]                 # associated resources (cards, datasets)
    └── functions: list[str]              # SQL functions used (e.g., "COUNT", "SUM")
"""

from __future__ import annotations

__all__ = [
    "BeastModeTemplate",
]

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ...base.exceptions import RouteError
from ...utils.logging import get_colored_logger
from ..DomoCard.kpi_definition import ColumnRef

if TYPE_CHECKING:
    from ...auth import DomoAuth
    from ...client.context import RouteContext

logger = get_colored_logger()

# Pattern matching DOMO_BEAST_MODE(nnn) references in expressions
_DOMO_BM_RE = re.compile(r"DOMO_BEAST_MODE\((\d+)\)")


def _strip_backticks(name: str | None) -> str | None:
    """Strip backticks from a column name if present."""
    if not name:
        return None
    stripped = name.strip("`")
    return stripped if stripped else name


@dataclass
class BeastModeTemplate:
    """Typed representation of a beast mode template from the functions API.

    Provides structured access to the beast mode's formula, column references,
    and metadata with convenience properties for lineage queries.

    Usage:
        template = BeastModeTemplate.from_dict(api_response)
        template.referenced_columns       # set[str] of source columns
        template.legacy_id                # "calculation_xxx-xxx" for card def lookup
        template.to_formula()             # convert to Formula for KpiDefinition
    """

    id: int = 0
    name: str = ""
    expression: str = ""
    legacy_id: str = ""
    status: str | None = None
    data_type: str | None = None
    column_positions: list[ColumnRef] = field(default_factory=list)
    non_aggregated_columns: list[str] = field(default_factory=list)
    locked: bool = False
    hidden: bool = False
    variable: bool = False
    aggregated: bool = False
    links: list[dict[str, Any]] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)
    owner: int | None = None
    archived: bool = False
    _resolved_refs: dict[int, BeastModeTemplate] = field(
        default_factory=dict, repr=False
    )

    # ---- Convenience properties ----

    @property
    def referenced_columns(self) -> set[str]:
        """All dataset columns referenced by this beast mode.

        Combines columnPositions and nonAggregatedColumns,
        stripping backticks from column names. Also includes
        columns from resolved DOMO_BEAST_MODE references.
        """
        cols: set[str] = set()
        for cp in self.column_positions:
            name = _strip_backticks(cp.column_name)
            if name:
                cols.add(name)
        for c in self.non_aggregated_columns:
            name = _strip_backticks(c)
            if name:
                cols.add(name)
        # Include columns from resolved DOMO_BEAST_MODE refs
        for template in self._resolved_refs.values():
            cols.update(template.referenced_columns)
        return cols

    @property
    def dataset_ids(self) -> set[str]:
        """Dataset IDs this beast mode is linked to."""
        return {
            link["resource"]["id"]
            for link in self.links
            if isinstance(link, dict)
            and isinstance(link.get("resource"), dict)
            and link["resource"].get("type") == "DATA_SOURCE"
            and link["resource"].get("id")
        }

    @property
    def domo_beast_mode_refs(self) -> list[int]:
        """Template IDs referenced via DOMO_BEAST_MODE(nnn) in the expression.

        Domo beast modes can reference other beast modes using the syntax
        ``DOMO_BEAST_MODE(template_id)``. This property extracts those
        numeric template IDs from the expression string.

        Returns:
            List of integer template IDs referenced by this expression.
        """
        return [int(m) for m in _DOMO_BM_RE.findall(self.expression)]

    @property
    def resolved_expression(self) -> str:
        """Expression with DOMO_BEAST_MODE refs replaced by their expressions.

        After calling ``resolve_domo_beast_mode_refs``, this returns the
        expression with ``DOMO_BEAST_MODE(nnn)`` replaced by the referenced
        beast mode's actual SQL expression. Falls back to the raw expression
        if not resolved.
        """
        if not self._resolved_refs:
            return self.expression
        result = self.expression
        for template_id, template in self._resolved_refs.items():
            result = result.replace(
                f"DOMO_BEAST_MODE({template_id})",
                f"({template.expression})",
            )
        return result

    async def resolve_domo_beast_mode_refs(
        self,
        auth: DomoAuth,
        *,
        context: RouteContext | None = None,
        **context_kwargs,
    ) -> dict[int, BeastModeTemplate]:
        """Fetch and resolve DOMO_BEAST_MODE(nnn) references in the expression.

        Domo beast modes can reference other beast modes using the syntax
        ``DOMO_BEAST_MODE(template_id)``. This method fetches the referenced
        templates and stores them for use by ``resolved_expression`` and
        ``referenced_columns``.

        Args:
            auth: Authentication object for API requests
            context: Optional RouteContext for request configuration

        Returns:
            Dict mapping template IDs to their resolved BeastModeTemplate instances.
        """
        from ...routes import beastmode as beastmode_routes

        context = RouteContext.build_context(context=context, **context_kwargs)

        refs = self.domo_beast_mode_refs
        if not refs:
            self._resolved_refs = {}
            return self._resolved_refs

        for template_id in refs:
            if template_id in self._resolved_refs:
                continue
            try:
                res = await beastmode_routes.get_beastmode_by_id(
                    auth=auth,
                    beastmode_id=str(template_id),
                    include_hidden=True,
                    context=context,
                )
                if res.is_success:
                    self._resolved_refs[template_id] = BeastModeTemplate.from_dict(
                        res.response
                    )
            except RouteError as e:
                # Best-effort: a ref that can't be fetched (deleted, no
                # permission, ...) is left out of _resolved_refs rather than
                # aborting the whole batch. Downstream consumers that need a
                # fully self-contained expression (e.g. OSI metric export)
                # must check for remaining DOMO_BEAST_MODE(...) tokens in
                # resolved_expression and treat that as a hard failure —
                # this method itself stays best-effort/logged, never silent.
                await logger.warning(
                    "resolve_domo_beast_mode_refs: failed to resolve "
                    f"DOMO_BEAST_MODE({template_id}) referenced by beast mode "
                    f"{self.id} ({self.name!r}): {e}"
                )

        return self._resolved_refs

    def to_formula(self):
        """Convert to a Formula dataclass for merging into KpiDefinition.

        Returns:
            Formula instance with id, name, formula, and column references
            populated from this template. If DOMO_BEAST_MODE refs have been
            resolved, ``resolved_formula`` will contain the human-readable
            expression with refs replaced by names.
        """
        from ..DomoCard.kpi_definition import Formula

        resolved = None
        if self._resolved_refs:
            resolved = self.resolved_expression

        return Formula(
            id=self.legacy_id,
            name=self.name,
            formula=self.expression,
            resolved_formula=resolved,
            status=self.status,
            data_type=self.data_type,
            column_positions=self.column_positions,
            non_aggregated_columns=self.non_aggregated_columns,
            template_id=self.id,
            variable=self.variable,
            persisted_on_data_source=True,
            is_aggregatable=self.aggregated,
        )

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> BeastModeTemplate:
        """Build a BeastModeTemplate from the template API response.

        Args:
            obj: Full API response dict from /api/query/v1/functions/template/{id}
        """
        return cls(
            id=obj.get("id", 0),
            name=obj.get("name", ""),
            expression=obj.get("expression", ""),
            legacy_id=obj.get("legacyId", ""),
            status=obj.get("status"),
            data_type=obj.get("dataType"),
            column_positions=[
                ColumnRef.from_dict(cp) for cp in obj.get("columnPositions", [])
            ],
            non_aggregated_columns=obj.get("nonAggregatedColumns", []),
            locked=obj.get("locked", False),
            hidden=obj.get("hidden", False),
            variable=obj.get("variable", False),
            aggregated=obj.get("aggregated", False),
            links=obj.get("links", []),
            functions=obj.get("functions", []),
            owner=obj.get("owner"),
            archived=obj.get("archived", False),
        )
