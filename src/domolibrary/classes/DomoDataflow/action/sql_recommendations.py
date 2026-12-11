"""Recommendations and assumptions for Magic ETL SQL conversion, loaded from YAML.

Package defaults ship in ``sql_recommendations.yaml``. A project passes its own file of the same
shape to ``load_recommendations``. Config only: a rule sets a directive, there are no custom tile
handler classes.

Resolution order for one directive on one tile, most to least specific:
action type plus operation, action type, operation, default. Within a level a project rule beats
a package rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

__all__ = [
    "DIRECTIVES",
    "PACKAGE_RULES_RESOURCE",
    "STATEMENT_VALUES",
    "Recommendation",
    "RecommendationConfigError",
    "RecommendationSet",
    "load_recommendations",
]

PACKAGE_RULES_RESOURCE = "sql_recommendations.yaml"

DIRECTIVES = frozenset({"rewrite_functions", "statement", "placement"})
STATEMENT_VALUES = frozenset({"SELECT", "ALTER"})
SUPPORTED_VERSIONS = frozenset({1})
_TOP_LEVEL_KEYS = frozenset({"version", "rules"})
_RULE_KEYS = frozenset({"id", "directive", "value", "why", "action_type", "operation"})

_SOURCE_PACKAGE = "package"
_SOURCE_PROJECT = "project"


class RecommendationConfigError(ValueError):
    """A recommendations YAML file is malformed."""


@dataclass(frozen=True)
class Recommendation:
    """One rule: set ``directive`` to ``value`` for tiles matching ``action_type``/``operation``."""

    id: str
    directive: str
    value: Any
    why: str
    source: str
    action_type: str | None = None
    operation: str | None = None

    @property
    def level(self) -> int:
        """0 = action type + operation, 1 = action type, 2 = operation, 3 = default."""
        if self.action_type and self.operation:
            return 0
        if self.action_type:
            return 1
        if self.operation:
            return 2
        return 3


@dataclass(frozen=True)
class RecommendationSet:
    """The rules in force for one conversion run."""

    rules: tuple[Recommendation, ...]

    def resolve(
        self, action_type: str, operation: str | None, directive: str
    ) -> Recommendation | None:
        """Return the most specific rule for ``directive``, or None when no rule matches."""
        tile_type = action_type.lower()
        best: Recommendation | None = None
        for rule in self.rules:
            if rule.directive != directive:
                continue
            if rule.action_type and rule.action_type.lower() != tile_type:
                continue
            if rule.operation and rule.operation.lower() != (operation or "").lower():
                continue
            if best is None or _rank(rule) < _rank(best):
                best = rule
        return best


def _rank(rule: Recommendation) -> tuple[int, int]:
    # Lower wins: more specific level first, then project before package.
    return (rule.level, 0 if rule.source == _SOURCE_PROJECT else 1)


def _validate_value(directive: str, value: Any, label: str) -> None:
    if directive == "rewrite_functions" and not isinstance(value, dict):
        raise RecommendationConfigError(
            f"{label}: rewrite_functions value must be a mapping of function name to function name"
        )
    if directive == "statement" and (
        not isinstance(value, str) or value.upper() not in STATEMENT_VALUES
    ):
        raise RecommendationConfigError(
            f"{label}: statement value {value!r} is not one of {sorted(STATEMENT_VALUES)}"
        )
    if directive == "placement" and not isinstance(value, str):
        raise RecommendationConfigError(
            f"{label}: placement value {value!r} must be a string"
        )


def _validate_header(data: dict[str, Any], origin: str) -> None:
    unknown_top = sorted(set(data) - _TOP_LEVEL_KEYS)
    if unknown_top:
        raise RecommendationConfigError(
            f"{origin}: unknown top-level keys {unknown_top}; expected {sorted(_TOP_LEVEL_KEYS)}"
        )
    version = data.get("version", 1)
    if version not in SUPPORTED_VERSIONS:
        raise RecommendationConfigError(
            f"{origin}: unsupported version {version!r}; supported {sorted(SUPPORTED_VERSIONS)}"
        )


def _parse_rules(text: str, source: str, origin: str) -> list[Recommendation]:
    data = yaml.safe_load(text) or {}
    if not isinstance(data, dict):
        raise RecommendationConfigError(f"{origin}: top level must be a mapping")
    _validate_header(data, origin)
    raw_rules = data.get("rules") or []
    if not isinstance(raw_rules, list):
        raise RecommendationConfigError(f"{origin}: 'rules' must be a list")

    parsed: list[Recommendation] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_rules):
        label = f"{origin}: rule #{index + 1}"
        if not isinstance(raw, dict):
            raise RecommendationConfigError(f"{label} must be a mapping")
        rule_id = raw.get("id")
        if not rule_id:
            raise RecommendationConfigError(f"{label} is missing 'id'")
        if rule_id in seen_ids:
            raise RecommendationConfigError(f"{origin}: duplicate rule id {rule_id!r}")
        seen_ids.add(rule_id)
        label = f"{origin}: rule {rule_id!r}"
        unknown = sorted(set(raw) - _RULE_KEYS)
        if unknown:
            raise RecommendationConfigError(
                f"{label} has unknown keys {unknown}; expected {sorted(_RULE_KEYS)}"
            )
        directive = raw.get("directive")
        if directive not in DIRECTIVES:
            raise RecommendationConfigError(
                f"{label} has unknown directive {directive!r}; expected one of {sorted(DIRECTIVES)}"
            )
        if "value" not in raw:
            raise RecommendationConfigError(f"{label} is missing 'value'")
        if not raw.get("why"):
            raise RecommendationConfigError(f"{label} is missing 'why'")
        _validate_value(directive, raw["value"], label)
        parsed.append(
            Recommendation(
                id=str(rule_id),
                directive=directive,
                value=raw["value"],
                why=str(raw["why"]),
                source=source,
                action_type=raw.get("action_type"),
                operation=raw.get("operation"),
            )
        )
    return parsed


def load_recommendations(
    project_path: Path | str | None = None,
    *,
    package_path: Path | str | None = None,
    include_defaults: bool = True,
) -> RecommendationSet:
    """Load package defaults and an optional project override file.

    Args:
        project_path: Project override YAML. Must exist when given.
        package_path: Replace the shipped defaults file (used by tests and forks).
        include_defaults: False loads only ``project_path``.

    Raises:
        FileNotFoundError: a given path does not exist.
        RecommendationConfigError: a file is malformed.
    """
    rules: list[Recommendation] = []
    if include_defaults:
        if package_path is not None:
            origin = str(package_path)
            text = Path(package_path).read_text(encoding="utf-8")
        else:
            origin = PACKAGE_RULES_RESOURCE
            text = (
                resources.files(__package__)
                .joinpath(PACKAGE_RULES_RESOURCE)
                .read_text(encoding="utf-8")
            )
        rules.extend(_parse_rules(text, _SOURCE_PACKAGE, origin))
    if project_path is not None:
        path = Path(project_path)
        rules.extend(
            _parse_rules(path.read_text(encoding="utf-8"), _SOURCE_PROJECT, str(path))
        )
    return RecommendationSet(rules=tuple(rules))
