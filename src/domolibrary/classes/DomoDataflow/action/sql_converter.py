"""SQL conversion helpers for DomoDataflow actions.

These helpers provide a lightweight approximation layer that maps Magic ETL
action tiles to SQL snippets. The output is intended for analysis and
documentation, not direct execution without review.
"""

from __future__ import annotations

import re
from collections import defaultdict, deque
import dataclasses
from typing import Any

from .sql_recommendations import Recommendation, RecommendationSet

# What a tile does, independent of its Magic ETL type. Recommendation rules match on this.
_TILE_OPERATIONS: dict[str, str] = {
    "expressionevaluator": "formula",
    "mergejoin": "join",
    "join": "join",
    "joindata": "join",
    "metadata": "alter",
    "altercolumns": "alter",
    "setcolumntype": "alter",
    "cast": "alter",
    "groupby": "aggregate",
    "aggregate": "aggregate",
    "loadfromvault": "load",
    "publishtovault": "publish",
    "outputdataset": "publish",
    "datasetoutput": "publish",
    "output": "publish",
}

_QUOTED_SEGMENT = re.compile(r"(`[^`]*`|'(?:[^']|'')*'|\"[^\"]*\")")


@dataclasses.dataclass
class _TileConversion:
    sql: str
    applied_rules: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    placement: str | None = None


def tile_operation(action_or_dict: Any) -> str | None:
    """Return the operation a tile performs (formula, join, alter, ...), or None if unclassified."""
    return _TILE_OPERATIONS.get(_tile_type(action_or_dict).lower())


def _applied(rule: Recommendation) -> dict[str, Any]:
    return {
        "rule_id": rule.id,
        "directive": rule.directive,
        "value": rule.value,
        "why": rule.why,
        "source": rule.source,
        "level": rule.level,
    }


def _comment(text: str) -> str:
    """One SQL comment line: newlines collapsed and ';' replaced so a statement splitter can't be fooled."""
    return "-- " + " ".join(text.replace(";", ",").split())


def _cite(sql: str, applied: list[dict[str, Any]]) -> str:
    """Insert one comment per applied rule under the tile's header comment."""
    if not applied:
        return sql
    header, _, rest = sql.partition("\n")
    lines = [
        _comment(
            f"Recommendation applied [{a['rule_id']}] {a['directive']}={a['value']}: {a['why']}"
        )
        for a in applied
    ]
    return "\n".join([header, *lines, rest])


def _rewrite_functions(expression: str, rewrites: dict[str, str]) -> str:
    """Rename function calls outside quoted identifiers and string literals."""
    lookup = {k.upper(): v for k, v in rewrites.items()}
    pattern = re.compile(
        r"(?<![\w`])(" + "|".join(re.escape(k) for k in lookup) + r")(?=\s*\()",
        re.IGNORECASE,
    )
    parts = _QUOTED_SEGMENT.split(expression)
    for i in range(0, len(parts), 2):  # even indexes are outside quotes
        parts[i] = pattern.sub(lambda m: lookup[m.group(1).upper()], parts[i])
    return "".join(parts)


def quote_identifier(value: Any) -> str:
    if value is None:
        return "`UNKNOWN`"
    return f"`{str(value).replace('`', '``')}`"


def quote_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def normalize_join_type(join_type: str | None) -> str:
    if not join_type:
        return "INNER JOIN"
    jt = str(join_type).upper().strip()
    mapping = {
        "LEFT OUTER": "LEFT JOIN",
        "LEFT": "LEFT JOIN",
        "RIGHT OUTER": "RIGHT JOIN",
        "RIGHT": "RIGHT JOIN",
        "FULL OUTER": "FULL OUTER JOIN",
        "FULL": "FULL OUTER JOIN",
        "INNER": "INNER JOIN",
        "OUTER": "FULL OUTER JOIN",
    }
    return mapping.get(jt, f"{jt} JOIN")


def _as_raw_dict(action_or_dict: Any) -> dict[str, Any]:
    if isinstance(action_or_dict, dict):
        return action_or_dict
    raw = getattr(action_or_dict, "raw", None)
    if isinstance(raw, dict):
        return raw
    return {}


def _tile_name(action_or_dict: Any) -> str:
    if hasattr(action_or_dict, "name") and action_or_dict.name:
        return action_or_dict.name
    raw = _as_raw_dict(action_or_dict)
    return (
        raw.get("name")
        or raw.get("label")
        or raw.get("displayName")
        or raw.get("title")
        or _tile_id(action_or_dict)
    )


def _tile_type(action_or_dict: Any) -> str:
    if hasattr(action_or_dict, "action_type") and action_or_dict.action_type:
        return action_or_dict.action_type
    raw = _as_raw_dict(action_or_dict)
    return (
        raw.get("type")
        or raw.get("actionType")
        or raw.get("tileType")
        or raw.get("operation")
        or raw.get("operator")
        or "Unknown"
    )


def _tile_id(action_or_dict: Any) -> str:
    if hasattr(action_or_dict, "id") and action_or_dict.id:
        return str(action_or_dict.id)
    raw = _as_raw_dict(action_or_dict)
    return str(
        raw.get("id")
        or raw.get("actionId")
        or raw.get("tileId")
        or raw.get("nodeId")
        or raw.get("name")
        or "unknown_step"
    )


def conversion_status(action_or_dict: Any) -> str:
    tile_type = _tile_type(action_or_dict).lower()
    full = {
        "loadfromvault",
        "metadata",
        "selectvalues",
        "expressionevaluator",
        "unique",
        "mergejoin",
        "filter",
        "groupby",
        "unionall",
        "publishtovault",
        "sql",
        "constant",
    }
    partial = {"datecalculator", "textformatting"}

    if tile_type in full:
        return "Converted"
    if tile_type in partial:
        return "Partial"
    return "Manual Review"


def _loadfromvault_to_sql(tile: dict[str, Any], name: str) -> str:
    dataset_id = tile.get("dataSourceId") or "UNKNOWN_DATASET_ID"
    return f"""-- {name}
-- Loads Domo source dataset
-- Source dataset name: {name}
-- Source dataset ID: {dataset_id}
SELECT *
FROM {quote_identifier(name)};"""


def _metadata_to_sql(tile: dict[str, Any], name: str, previous_step: str) -> str:
    fields = tile.get("fields", [])
    if not fields:
        return f"""-- {name}
SELECT *
FROM {previous_step};"""

    select_parts: list[str] = []
    removed: list[str] = []
    for field in fields:
        source = field.get("name")
        rename = field.get("rename")
        remove = field.get("remove", False)
        target_type = field.get("type")
        if remove:
            removed.append(str(source))
            continue
        if not source:
            continue

        expr = quote_identifier(source)
        if target_type:
            expr = f"CAST({expr} AS {target_type})"
        if rename and rename != source:
            expr = f"{expr} AS {quote_identifier(rename)}"
        select_parts.append(expr)

    select_sql = ",\n  ".join(select_parts) if select_parts else "*"
    remove_note = ""
    if removed:
        remove_note = "-- Removed columns: " + ", ".join(removed) + "\n"
    return f"""-- {name}
-- Metadata / alter columns / rename fields
{remove_note}SELECT
  {select_sql}
FROM {previous_step};"""


def _metadata_to_alter_sql(
    tile: dict[str, Any], name: str, previous_step: str, output_step: str
) -> str | None:
    """ALTER TABLE form of a metadata tile, or None when no field changes anything."""
    clauses: list[str] = []
    for field_def in tile.get("fields", []):
        source = field_def.get("name")
        if not source:
            continue
        if field_def.get("remove", False):
            clauses.append(f"DROP COLUMN {quote_identifier(source)}")
            continue
        if field_def.get("type"):
            clauses.append(
                f"MODIFY COLUMN {quote_identifier(source)} {field_def['type']}"
            )
        rename = field_def.get("rename")
        if rename and rename != source:
            clauses.append(
                f"RENAME COLUMN {quote_identifier(source)} TO {quote_identifier(rename)}"
            )
    if not clauses:
        return None
    body = ",\n  ".join(clauses)
    # Copy first, then alter the copy: the upstream step may feed sibling tiles
    # and must never be mutated. The final SELECT is the tile's output relation.
    return f"""-- {name}
-- Metadata / alter columns / rename fields
CREATE TABLE {output_step} AS
SELECT *
FROM {previous_step};
ALTER TABLE {output_step}
  {body};
SELECT *
FROM {output_step};"""


def _expression_to_sql(
    tile: dict[str, Any],
    name: str,
    previous_step: str,
    rewrites: dict[str, str] | None,
) -> tuple[str, bool]:
    """Formula tile as SELECT *, <expr> AS <name>. Returns (sql, whether a rewrite changed anything)."""
    changed = False
    parts: list[str] = []
    for expr in tile.get("expressions", []) or []:
        out_name = expr.get("name")
        text = expr.get("expression")
        if not out_name or not text:
            continue
        if rewrites:
            rewritten = _rewrite_functions(text, rewrites)
            changed = changed or rewritten != text
            text = rewritten
        parts.append(f"{text} AS {quote_identifier(out_name)}")
    if not parts:
        return (
            f"""-- {name}
SELECT *
FROM {previous_step};""",
            False,
        )
    body = ",\n  ".join(parts)
    return (
        f"""-- {name}
-- Formula / add calculated columns
SELECT
  *,
  {body}
FROM {previous_step};""",
        changed,
    )


def _groupby_to_sql(tile: dict[str, Any], name: str, previous_step: str) -> str:
    groups = tile.get("groups", [])
    fields = tile.get("fields", [])

    group_names = [
        quote_identifier(group.get("name")) for group in groups if group.get("name")
    ]
    group_sql = ",\n  ".join(group_names)

    agg_parts: list[str] = []
    for field in fields:
        output_name = field.get("name", "metric")
        source = field.get("source")
        agg_type = str(field.get("type", "SUM")).upper()
        expression = field.get("expression")
        if expression:
            agg_expr = f"{agg_type}({expression}) AS {quote_identifier(output_name)}"
        elif source:
            if agg_type in ("COUNT", "COUNT_DISTINCT"):
                if agg_type == "COUNT_DISTINCT":
                    agg_expr = f"COUNT(DISTINCT {quote_identifier(source)}) AS {quote_identifier(output_name)}"
                else:
                    agg_expr = f"COUNT({quote_identifier(source)}) AS {quote_identifier(output_name)}"
            else:
                agg_expr = f"{agg_type}({quote_identifier(source)}) AS {quote_identifier(output_name)}"
        else:
            agg_expr = f"{agg_type}(*) AS {quote_identifier(output_name)}"
        agg_parts.append(agg_expr)

    if group_sql and agg_parts:
        select_sql = group_sql + ",\n  " + ",\n  ".join(agg_parts)
    elif group_sql:
        select_sql = group_sql
    elif agg_parts:
        select_sql = ",\n  ".join(agg_parts)
    else:
        select_sql = "/* TODO: group fields */,\n  /* TODO: aggregate fields */"

    group_by_clause = f"\nGROUP BY\n  {group_sql}" if group_sql else ""
    return f"""-- {name}
SELECT
  {select_sql}
FROM {previous_step}{group_by_clause};"""


def _publishtovault_to_sql(tile: dict[str, Any], name: str, previous_step: str) -> str:
    output_name = (
        tile.get("dataSource", {}).get("name") or tile.get("dataSourceName") or name
    )
    output_id = (
        tile.get("dataSource", {}).get("guid")
        or tile.get("dataSourceId")
        or "OUTPUT_DATASET_ID"
    )
    return f"""-- {name}
-- Publishes final output dataset
-- Output dataset name: {output_name}
-- Output dataset ID: {output_id}
CREATE OR REPLACE TABLE {quote_identifier(output_name)} AS
SELECT *
FROM {previous_step};"""


def _mergejoin_to_sql(tile: dict[str, Any], name: str, input_steps: list[str]) -> str:
    left_step = (
        input_steps[0]
        if len(input_steps) > 0 and input_steps[0] != "None"
        else "left_step"
    )
    right_step = input_steps[1] if len(input_steps) > 1 else "right_step"
    join_sql_type = normalize_join_type(tile.get("joinType", "INNER"))
    keys1 = tile.get("keys1", [])
    keys2 = tile.get("keys2", [])
    join_conditions = [
        f"l.{quote_identifier(left_key)} = r.{quote_identifier(right_key)}"
        for left_key, right_key in zip(keys1, keys2)  # noqa: B905
    ]
    on_sql = "\n  AND ".join(join_conditions) or "/* TODO join condition */"
    return f"""-- {name}
-- Relationship type: {tile.get("relationshipType", "Unknown")}
SELECT
  *
FROM {left_step} l
{join_sql_type} {right_step} r
  ON {on_sql};"""


def _convert_tile(
    action_or_dict: Any,
    *,
    previous_step: str,
    input_steps: list[str] | None,
    input_names: list[str] | None,
    recommendations: RecommendationSet | None,
    output_step: str,
) -> _TileConversion:
    tile = _as_raw_dict(action_or_dict)
    name = _tile_name(action_or_dict)
    raw_type = _tile_type(action_or_dict)
    tile_type = raw_type.lower()
    operation = _TILE_OPERATIONS.get(tile_type)
    input_steps = input_steps or [previous_step]
    input_names = input_names or ["None"]
    previous_step = (
        input_steps[0] if input_steps and input_steps[0] != "None" else previous_step
    )

    def resolve(directive: str) -> Recommendation | None:
        if recommendations is None:
            return None
        return recommendations.resolve(raw_type, operation, directive)

    if tile_type == "loadfromvault":
        return _TileConversion(_loadfromvault_to_sql(tile, name))
    if tile_type in ("metadata", "altercolumns", "setcolumntype", "cast"):
        rule = resolve("statement")
        if rule is not None and str(rule.value).upper() == "ALTER":
            alter_sql = _metadata_to_alter_sql(tile, name, previous_step, output_step)
            if alter_sql is not None:
                applied = [_applied(rule)]
                return _TileConversion(_cite(alter_sql, applied), applied)
        return _TileConversion(_metadata_to_sql(tile, name, previous_step))
    if tile_type == "expressionevaluator":
        rule = resolve("rewrite_functions")
        sql, changed = _expression_to_sql(
            tile, name, previous_step, rule.value if rule else None
        )
        applied = [_applied(rule)] if rule is not None and changed else []
        return _TileConversion(_cite(sql, applied), applied)
    if tile_type in ("groupby", "aggregate"):
        return _TileConversion(_groupby_to_sql(tile, name, previous_step))
    if tile_type in ("publishtovault", "outputdataset", "datasetoutput", "output"):
        return _TileConversion(_publishtovault_to_sql(tile, name, previous_step))
    if tile_type in ("mergejoin", "join", "joindata"):
        sql = _mergejoin_to_sql(tile, name, input_steps)
        rule = resolve("placement")
        if rule is None:
            return _TileConversion(sql)
        applied = [_applied(rule)]
        return _TileConversion(_cite(sql, applied), applied, placement=str(rule.value))

    # Reuse conservative fallback behavior for unsupported/unknown tile types.
    return _TileConversion(
        f"""-- {name}
-- Unsupported or unknown Magic ETL tile type: {raw_type}
-- This step requires manual review.
SELECT *
FROM {previous_step};"""
    )


def tile_to_sql(
    action_or_dict: Any,
    *,
    previous_step: str = "source_dataset",
    input_steps: list[str] | None = None,
    input_names: list[str] | None = None,
    recommendations: RecommendationSet | None = None,
    output_step: str = "step_out",
) -> str:
    """Convert a single tile/action into SQL approximation.

    ``output_step`` names the table an ALTER-style tile builds (copy, then alter the copy).

    ``recommendations`` (see ``load_recommendations``) applies YAML rules; the SQL carries a
    comment citing each rule applied. With None, no rule is applied.
    """
    return _convert_tile(
        action_or_dict,
        previous_step=previous_step,
        input_steps=input_steps,
        input_names=input_names,
        recommendations=recommendations,
        output_step=output_step,
    ).sql


def _topo_sort_actions(actions: list[Any]) -> list[Any]:
    id_map: dict[str, Any] = {_tile_id(a): a for a in actions}
    incoming: dict[str, int] = defaultdict(int)
    graph: dict[str, list[str]] = defaultdict(list)

    for action in actions:
        aid = _tile_id(action)
        raw = _as_raw_dict(action)
        depends_on = getattr(action, "depends_on", None)
        if depends_on is None:
            depends_on = raw.get("dependsOn", [])
        for parent_id in depends_on or []:
            src = str(parent_id)
            graph[src].append(aid)
            incoming[aid] += 1

    queue = deque([aid for aid in id_map if incoming[aid] == 0])
    ordered: list[Any] = []

    while queue:
        aid = queue.popleft()
        ordered.append(id_map[aid])
        for child in graph[aid]:
            incoming[child] -= 1
            if incoming[child] == 0:
                queue.append(child)

    seen_ids = {_tile_id(a) for a in ordered}
    for action in actions:
        if _tile_id(action) not in seen_ids:
            ordered.append(action)

    return ordered


def convert_entire_workflow_to_sql_tiles(
    actions: list[Any], recommendations: RecommendationSet | None = None
) -> list[dict[str, Any]]:
    """Convert a full action list into ordered SQL tile approximations.

    Each result dict contains:
        step_number, step_name, tile_id, tile_name, tile_type,
        input_steps, input_names, output_steps, output_names,
        conversion_status, sql, applied_rules, placement

    ``applied_rules`` lists each recommendation rule applied to the tile (rule_id, directive,
    value, why, source, level); ``placement`` is the join placement advice, else None.
    """
    ordered = _topo_sort_actions(actions)
    step_lookup = {
        _tile_id(action): f"step_{idx}" for idx, action in enumerate(ordered, start=1)
    }
    name_lookup = {_tile_id(action): _tile_name(action) for action in ordered}

    # Build reverse edge map: tile_id → list of step_names that consume it
    _children: dict[str, list[str]] = defaultdict(list)
    _child_names: dict[str, list[str]] = defaultdict(list)
    for action in ordered:
        aid = _tile_id(action)
        raw = _as_raw_dict(action)
        depends_on = getattr(action, "depends_on", None)
        if depends_on is None:
            depends_on = raw.get("dependsOn", [])
        for pid in depends_on or []:
            child_step = step_lookup.get(aid, aid)
            child_name = name_lookup.get(aid, aid)
            parent_id = str(pid)
            if child_step not in _children[parent_id]:
                _children[parent_id].append(child_step)
            if child_name not in _child_names[parent_id]:
                _child_names[parent_id].append(child_name)

    result: list[dict[str, Any]] = []
    for idx, action in enumerate(ordered, start=1):
        aid = _tile_id(action)
        raw = _as_raw_dict(action)
        depends_on = getattr(action, "depends_on", None)
        if depends_on is None:
            depends_on = raw.get("dependsOn", [])

        input_steps = [
            step_lookup.get(str(pid), str(pid)) for pid in (depends_on or [])
        ] or ["None"]
        input_names = [
            name_lookup.get(str(pid), str(pid)) for pid in (depends_on or [])
        ] or ["None"]

        output_steps = _children.get(aid) or ["Final / Output"]
        output_names = _child_names.get(aid) or ["Final / Output"]

        previous_step = "source_dataset"
        if input_steps and input_steps[0] != "None":
            previous_step = input_steps[0]

        converted = _convert_tile(
            action,
            previous_step=previous_step,
            input_steps=input_steps,
            input_names=input_names,
            recommendations=recommendations,
            output_step=f"step_{idx}",
        )

        result.append(
            {
                "step_number": idx,
                "step_name": f"step_{idx}",
                "tile_id": aid,
                "tile_name": _tile_name(action),
                "tile_type": _tile_type(action),
                "input_steps": input_steps,
                "input_names": input_names,
                "output_steps": output_steps,
                "output_names": output_names,
                "conversion_status": conversion_status(action),
                "sql": converted.sql,
                "applied_rules": converted.applied_rules,
                "placement": converted.placement,
            }
        )

    return result


def format_conversion_report(tiles: list[dict[str, Any]]) -> str:
    """Markdown report of a conversion: one line per tile, each applied rule with its reason."""
    lines = ["# Magic ETL SQL conversion report", ""]
    for tile in tiles:
        lines.append(
            f"- step {tile['step_number']} `{tile['tile_name']}` "
            f"({tile['tile_type']}): {tile['conversion_status']}"
        )
        for rule in tile.get("applied_rules", []):
            lines.append(
                f"  - rule `{rule['rule_id']}` ({rule['source']}) "
                f"{rule['directive']}={rule['value']}"
            )
            lines.append(f"    why: {rule['why']}")
    return "\n".join(lines) + "\n"
