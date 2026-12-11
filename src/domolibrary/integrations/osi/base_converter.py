"""Shared base implementation for OSI semantic converters."""

from __future__ import annotations

__all__ = ["OsiConverter", "UnresolvedBeastModeReferenceError"]

import json
import os
import re
from typing import Any

import yaml

from ...classes.DomoBeastMode.template_definition import BeastModeTemplate
from .converter import SemanticConverter
from .models import OsiDimension, OsiEntity, OsiMetric, OsiSemanticModel

# Beast Mode SQL function -> a Domo-vendor aggregation label. This is NOT
# an OSI field (OSI's metrics[] has no "aggregation" key — confirmed against
# core-spec/spec.yaml at both the osi-0.1.1-rc1 tag and the current
# 0.2.0.dev0 draft); it is DOMO-vendor-specific derived data that lives in
# OsiMetric.domo_extensions["aggregation"], never at the OSI top level.
#
# Only a single, recognized function maps cleanly to one of these; anything
# else (multiple functions, zero functions, an unrecognized function) falls
# back to expression-only (see _map_functions_to_aggregation) — no
# domo_extensions["aggregation"] key at all in that case.
#
# COUNT maps to the raw function name "count", not "count_distinct": Domo's
# COUNT(x) counts non-null rows, it does not imply DISTINCT. Whether the
# underlying SQL is COUNT(x) or COUNT(DISTINCT x) is only knowable from the
# expression itself, not from the function name alone — guessing distinctness
# from the function list would be wrong.
_FUNCTION_TO_AGGREGATION: dict[str, str] = {
    "SUM": "sum",
    "COUNT": "count",
    "AVG": "average",
    "MIN": "min",
    "MAX": "max",
}

# Matches a dangling DOMO_BEAST_MODE(nnn) token left in an expression after
# resolution was attempted (or skipped).
_DANGLING_BEAST_MODE_REF_RE = re.compile(r"DOMO_BEAST_MODE\((\d+)\)")


class UnresolvedBeastModeReferenceError(ValueError):
    """Raised when a Beast Mode's DOMO_BEAST_MODE() reference can't be resolved.

    Emitting an OSI metric with a dangling ``DOMO_BEAST_MODE(nnn)`` token
    would ship an expression that means nothing outside Domo. Callers must
    resolve refs via ``BeastModeTemplate.resolve_domo_beast_mode_refs()``
    before converting — this error means that either wasn't done, or the
    resolution attempt itself failed to reach every referenced template.
    """


class OsiConverter(SemanticConverter):
    """Base class providing shared column-classification and build helpers.

    Both DataModelConverter and DsvConverter inherit from this class.
    Subclasses must implement convert().
    """

    # -------------------------------------------------------------------------
    # AI Readiness helpers
    # -------------------------------------------------------------------------

    def _get_ai_readiness_map(self, dataset) -> dict:
        """Return a map of column_name -> AI_Readiness_Column, or {} if absent."""
        if not dataset or not dataset.AI_Readiness or not dataset.AI_Readiness.columns:
            return {}
        return {col.name: col for col in dataset.AI_Readiness.columns}

    # -------------------------------------------------------------------------
    # Column classification
    # -------------------------------------------------------------------------

    def _classify_column(
        self,
        col_name: str,
        col_type: str | None,
        join_keys: set[str],
        ar_map: dict,
    ) -> str:
        """Classify a column as 'entity', 'dimension', 'time_dimension', or 'metric'.

        Classification priority:
        1. Join key → entity
        2. AI_Readiness subType drives the classification
        3. Fallback: DATE/DATETIME/TIMESTAMP → time_dimension, else dimension
        """
        if col_name in join_keys:
            return "entity"

        ar_col = ar_map.get(col_name)
        if ar_col:
            sub = (ar_col.subType or "").upper()
            if sub == "METRIC":
                return "metric"
            if sub in ("TIME_DIMENSION", "TIME"):
                return "time_dimension"
            if sub == "DIMENSION":
                return "dimension"

        # Fallback by data type
        if col_type and col_type.upper() in ("DATE", "DATETIME", "TIMESTAMP"):
            return "time_dimension"

        return "dimension"

    # -------------------------------------------------------------------------
    # Object builders
    # -------------------------------------------------------------------------

    def _build_entity(
        self,
        col_name: str,
        is_primary: bool,
        domo_ext: dict | None = None,
    ) -> OsiEntity:
        return OsiEntity(
            name=col_name,
            type="primary" if is_primary else "foreign",
            domo_extensions=domo_ext or {},
        )

    def _build_dimension(
        self,
        col_name: str,
        col_type: str | None,
        ar_col=None,
    ) -> OsiDimension:
        # Determine semantic type
        dim_type = "categorical"
        if col_type and col_type.upper() in ("DATE", "DATETIME", "TIMESTAMP"):
            dim_type = "time"
        if (
            ar_col
            and ar_col.subType
            and ar_col.subType.upper() in ("TIME_DIMENSION", "TIME")
        ):
            dim_type = "time"

        description = (ar_col.description if ar_col else "") or ""
        synonyms = list(ar_col.synonyms if ar_col else [])
        domo_ext: dict[str, Any] = {}
        if ar_col:
            domo_ext["agent_enabled"] = ar_col.agentEnabled
            domo_ext["sub_type"] = ar_col.subType

        return OsiDimension(
            name=col_name,
            type=dim_type,
            description=description,
            synonyms=synonyms,
            domo_extensions=domo_ext,
        )

    # -------------------------------------------------------------------------
    # Metric builders (Phase 1.5)
    # -------------------------------------------------------------------------

    def _map_functions_to_aggregation(self, functions: list[str] | None) -> str | None:
        """Map a Beast Mode's SQL functions to a DOMO-vendor aggregation label.

        This is Domo-vendor-derived data, not an OSI field — callers store
        the result in ``OsiMetric.domo_extensions["aggregation"]``, never at
        the OSI top level (OSI's ``metrics[]`` has no ``aggregation`` key).

        Only a single, recognized aggregation function maps cleanly to a
        label (``sum``, ``count``, ``average``, ``min``, ``max``). Multiple
        functions, zero functions, or an unrecognized function all return
        ``None`` — the caller omits ``domo_extensions["aggregation"]``
        entirely and leaves the reader to fall back to the raw expression.
        """
        if not functions or len(functions) != 1:
            return None
        return _FUNCTION_TO_AGGREGATION.get(functions[0].upper())

    def _build_metric_from_ai_readiness(
        self,
        col_name: str,
        col_type: str | None,
        ar_col,
    ) -> OsiMetric:
        """Build an OsiMetric for a raw column flagged subType == 'METRIC'.

        Unlike a Beast Mode metric, this isn't a formula — AI Readiness is
        flagging a raw numeric column as an aggregatable measure.
        ``expression`` is just the column name; ``aggregation`` comes from
        AI Readiness' ``defaultAggregation`` when the API provided one.
        """
        domo_ext: dict[str, Any] = {}
        if ar_col:
            domo_ext["sub_type"] = ar_col.subType
            domo_ext["agent_enabled"] = ar_col.agentEnabled
            if ar_col.beastmodeId:
                domo_ext["beastmode_id"] = ar_col.beastmodeId
            if ar_col.defaultAggregation:
                domo_ext["functions"] = [ar_col.defaultAggregation]
                aggregation = self._map_functions_to_aggregation(
                    [ar_col.defaultAggregation]
                )
                if aggregation is not None:
                    domo_ext["aggregation"] = aggregation

        return OsiMetric(
            name=col_name,
            expression=col_name,
            datatype=col_type or "UNKNOWN",
            description=(ar_col.description if ar_col else "") or "",
            domo_extensions=domo_ext,
        )

    def _build_metric_from_beastmode(
        self,
        template: BeastModeTemplate,
        dataset_id: str,
        domo_instance: str | None = None,
    ) -> OsiMetric:
        """Build an OsiMetric from an aggregated Beast Mode template.

        ``expression`` uses ``template.resolved_expression`` so that any
        ``DOMO_BEAST_MODE(nnn)`` references are inlined and the exported
        expression is self-contained (see PRD "Classification rules" —
        Metrics, fallback route).

        Raises:
            UnresolvedBeastModeReferenceError: if the resolved expression
                still contains a dangling ``DOMO_BEAST_MODE(nnn)`` token —
                i.e. ``resolve_domo_beast_mode_refs()`` was not called, or
                failed to resolve every referenced template. We refuse to
                silently ship a Beast Mode reference that means nothing
                outside Domo.
        """
        expression = template.resolved_expression
        dangling = _DANGLING_BEAST_MODE_REF_RE.findall(expression)
        if dangling:
            raise UnresolvedBeastModeReferenceError(
                f"Beast Mode {template.id} ({template.name!r}) has unresolved "
                f"DOMO_BEAST_MODE() reference(s) {dangling} — call "
                "BeastModeTemplate.resolve_domo_beast_mode_refs() before "
                "converting to OSI."
            )

        aggregation = self._map_functions_to_aggregation(template.functions)

        domo_ext: dict[str, Any] = {
            "beastmode_template_id": template.id,
            "dataset_id": dataset_id,
            "legacy_id": template.legacy_id,
            "functions": list(template.functions),
        }
        if aggregation is not None:
            domo_ext["aggregation"] = aggregation
        if domo_instance:
            domo_ext["instance"] = domo_instance

        return OsiMetric(
            name=template.name,
            expression=expression,
            datatype=template.data_type or "UNKNOWN",
            domo_extensions=domo_ext,
        )

    # -------------------------------------------------------------------------
    # File export
    # -------------------------------------------------------------------------

    def export_to_file(
        self,
        output: list[OsiSemanticModel],
        file_path: str,
        format: str = "yaml",
        **options,
    ) -> None:
        """Export list of OsiSemanticModels to YAML or JSON.

        Args:
            output: Models from convert()
            file_path: Destination path
            format: "yaml" (default) or "json"
        """
        data = [m.to_dict() for m in output]
        os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            if format == "json":
                json.dump(data, f, indent=2)
            else:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
