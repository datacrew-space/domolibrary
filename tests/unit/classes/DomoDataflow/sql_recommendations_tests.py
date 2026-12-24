"""Recommendations for Magic ETL SQL conversion: YAML defaults, project overrides, cited rules."""

from __future__ import annotations

from pathlib import Path

import pytest

from domolibrary.classes.DomoDataflow.action.sql_converter import (
    convert_entire_workflow_to_sql_tiles,
    format_conversion_report,
)
from domolibrary.classes.DomoDataflow.action.sql_recommendations import (
    RecommendationConfigError,
    load_recommendations,
)


def _write(path: Path, text: str) -> Path:
    path.write_text(text)
    return path


def _formula_workflow(expression: str = "IFNULL(`a`, 0)") -> list[dict]:
    return [
        {"id": "1", "type": "LoadFromVault", "name": "src", "dataSourceId": "ds"},
        {
            "id": "2",
            "type": "ExpressionEvaluator",
            "name": "calc",
            "dependsOn": ["1"],
            "expressions": [{"name": "b", "expression": expression}],
        },
    ]


def _statements(sql: str) -> str:
    """The SQL with comment lines (header, rule citations) removed."""
    return "\n".join(line for line in sql.splitlines() if not line.startswith("--"))


def _tile(result: list[dict], tile_type: str) -> dict:
    return next(t for t in result if t["tile_type"] == tile_type)


# --- loading -----------------------------------------------------------------


def test_package_defaults_load_from_yaml():
    rules = load_recommendations()

    assert {r.id for r in rules.rules} >= {
        "formula-prefer-coalesce",
        "join-new-join-late",
        "alter-prefer-alter",
    }


def test_project_override_file_loads_alongside_defaults(tmp_path):
    project = _write(
        tmp_path / "rec.yaml",
        """
version: 1
rules:
  - id: project-rule
    operation: formula
    directive: rewrite_functions
    value: {NVL: COALESCE}
    why: house style
""",
    )

    rules = load_recommendations(project)

    ids = {r.id for r in rules.rules}
    assert "project-rule" in ids
    assert "formula-prefer-coalesce" in ids


def test_missing_project_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_recommendations(tmp_path / "nope.yaml")


def test_unknown_directive_raises(tmp_path):
    project = _write(
        tmp_path / "rec.yaml",
        "rules:\n  - id: x\n    directive: bogus\n    value: 1\n    why: w\n",
    )

    with pytest.raises(RecommendationConfigError, match="bogus"):
        load_recommendations(project)


def test_rule_without_why_raises(tmp_path):
    project = _write(
        tmp_path / "rec.yaml",
        "rules:\n  - id: x\n    directive: statement\n    value: ALTER\n",
    )

    with pytest.raises(RecommendationConfigError, match="why"):
        load_recommendations(project)


# --- resolution order --------------------------------------------------------


def test_resolution_order_is_action_plus_operation_then_action_then_operation_then_default(
    tmp_path,
):
    cfg = _write(
        tmp_path / "rec.yaml",
        """
rules:
  - {id: d, directive: placement, value: from-default, why: w}
  - {id: o, operation: join, directive: placement, value: from-operation, why: w}
  - {id: a, action_type: MergeJoin, directive: placement, value: from-action, why: w}
  - {id: ao, action_type: MergeJoin, operation: join, directive: placement, value: from-both, why: w}
""",
    )
    rules = load_recommendations(cfg, include_defaults=False)

    assert rules.resolve("MergeJoin", "join", "placement").id == "ao"
    assert rules.resolve("MergeJoin", "other", "placement").id == "a"
    assert rules.resolve("Filter", "join", "placement").id == "o"
    assert rules.resolve("Filter", "other", "placement").id == "d"
    assert rules.resolve("Filter", "other", "statement") is None


def test_action_type_match_is_case_insensitive(tmp_path):
    cfg = _write(
        tmp_path / "rec.yaml",
        "rules:\n  - {id: a, action_type: mergejoin, directive: placement, value: v, why: w}\n",
    )
    rules = load_recommendations(cfg, include_defaults=False)

    assert rules.resolve("MergeJoin", "join", "placement").id == "a"


def test_project_rule_wins_over_package_rule_at_same_level(tmp_path):
    project = _write(
        tmp_path / "rec.yaml",
        """
rules:
  - id: project-join
    operation: join
    directive: placement
    value: in_place
    why: project keeps joins where they are
""",
    )

    rules = load_recommendations(project)

    winner = rules.resolve("MergeJoin", "join", "placement")
    assert winner.id == "project-join"
    assert winner.source == "project"


def test_more_specific_package_rule_beats_less_specific_project_rule(tmp_path):
    project = _write(
        tmp_path / "rec.yaml",
        "rules:\n  - {id: proj, operation: join, directive: placement, value: x, why: w}\n",
    )
    pkg = _write(
        tmp_path / "pkg.yaml",
        "rules:\n  - {id: pkg, action_type: MergeJoin, operation: join, directive: placement, value: y, why: w}\n",
    )
    rules = load_recommendations(project, package_path=pkg)

    assert rules.resolve("MergeJoin", "join", "placement").id == "pkg"


# --- end to end --------------------------------------------------------------


def test_formula_tiles_prefer_coalesce_over_ifnull_and_cite_the_rule():
    result = convert_entire_workflow_to_sql_tiles(
        _formula_workflow(), recommendations=load_recommendations()
    )

    calc = _tile(result, "ExpressionEvaluator")
    assert "COALESCE(`a`, 0) AS `b`" in calc["sql"]
    assert "IFNULL" not in _statements(calc["sql"])
    assert "formula-prefer-coalesce" in calc["sql"]
    assert [r["rule_id"] for r in calc["applied_rules"]] == ["formula-prefer-coalesce"]
    assert calc["applied_rules"][0]["why"]
    assert calc["conversion_status"] == "Converted"


def test_without_recommendations_formula_is_left_as_written():
    result = convert_entire_workflow_to_sql_tiles(_formula_workflow())

    calc = _tile(result, "ExpressionEvaluator")
    assert "IFNULL(`a`, 0) AS `b`" in calc["sql"]
    assert calc["applied_rules"] == []


def test_join_tiles_prefer_a_new_join_moved_late_and_cite_the_rule():
    actions = [
        {"id": "1", "type": "LoadFromVault", "name": "l", "dataSourceId": "d1"},
        {"id": "2", "type": "LoadFromVault", "name": "r", "dataSourceId": "d2"},
        {
            "id": "3",
            "type": "MergeJoin",
            "name": "j",
            "dependsOn": ["1", "2"],
            "joinType": "LEFT",
            "keys1": ["k"],
            "keys2": ["k"],
        },
    ]

    result = convert_entire_workflow_to_sql_tiles(
        actions, recommendations=load_recommendations()
    )

    join = _tile(result, "MergeJoin")
    assert join["placement"] == "new_join_late"
    assert "join-new-join-late" in join["sql"]
    assert [r["rule_id"] for r in join["applied_rules"]] == ["join-new-join-late"]


def test_alter_operations_prefer_alter_over_select_and_cite_the_rule():
    actions = [
        {"id": "1", "type": "LoadFromVault", "name": "src", "dataSourceId": "ds"},
        {
            "id": "2",
            "type": "Metadata",
            "name": "meta",
            "dependsOn": ["1"],
            "fields": [
                {"name": "a", "rename": "b"},
                {"name": "c", "type": "BIGINT"},
                {"name": "d", "remove": True},
            ],
        },
    ]

    result = convert_entire_workflow_to_sql_tiles(
        actions, recommendations=load_recommendations()
    )

    meta = _tile(result, "Metadata")
    assert "ALTER TABLE step_2" in meta["sql"]
    assert "RENAME COLUMN `a` TO `b`" in meta["sql"]
    assert "MODIFY COLUMN `c` BIGINT" in meta["sql"]
    assert "DROP COLUMN `d`" in meta["sql"]
    assert [r["rule_id"] for r in meta["applied_rules"]] == ["alter-prefer-alter"]


def test_alter_without_recommendation_still_uses_select():
    actions = [
        {"id": "1", "type": "LoadFromVault", "name": "src", "dataSourceId": "ds"},
        {
            "id": "2",
            "type": "Metadata",
            "name": "meta",
            "dependsOn": ["1"],
            "fields": [{"name": "a", "rename": "b"}],
        },
    ]

    meta = _tile(convert_entire_workflow_to_sql_tiles(actions), "Metadata")

    assert "SELECT" in meta["sql"]
    assert "ALTER TABLE" not in meta["sql"]


def test_project_override_changes_generated_sql(tmp_path):
    project = _write(
        tmp_path / "rec.yaml",
        """
rules:
  - id: project-formula
    action_type: ExpressionEvaluator
    directive: rewrite_functions
    value: {IFNULL: NVL}
    why: warehouse only has NVL
""",
    )

    result = convert_entire_workflow_to_sql_tiles(
        _formula_workflow(), recommendations=load_recommendations(project)
    )

    calc = _tile(result, "ExpressionEvaluator")
    assert "NVL(`a`, 0) AS `b`" in calc["sql"]
    assert calc["applied_rules"][0]["rule_id"] == "project-formula"
    assert calc["applied_rules"][0]["source"] == "project"


def test_function_rewrite_only_touches_function_calls():
    result = convert_entire_workflow_to_sql_tiles(
        _formula_workflow("IFNULL(`IFNULL_flag`, 0) + MYIFNULL(1)"),
        recommendations=load_recommendations(),
    )

    sql = _tile(result, "ExpressionEvaluator")["sql"]
    assert "COALESCE(`IFNULL_flag`, 0)" in sql
    assert "MYIFNULL(1)" in sql


def test_report_cites_applied_rules():
    result = convert_entire_workflow_to_sql_tiles(
        _formula_workflow(), recommendations=load_recommendations()
    )

    report = format_conversion_report(result)

    assert "calc" in report
    assert "formula-prefer-coalesce" in report
    assert "why:" in report.lower()


# --- review fixes --------------------------------------------------------------


def test_alter_tile_still_produces_its_own_relation_for_downstream_tiles():
    actions = [
        {"id": "1", "type": "LoadFromVault", "name": "src", "dataSourceId": "ds"},
        {
            "id": "2",
            "type": "Metadata",
            "name": "meta",
            "dependsOn": ["1"],
            "fields": [{"name": "a", "rename": "b"}],
        },
        {
            "id": "3",
            "type": "Filter",
            "name": "after",
            "dependsOn": ["2"],
        },
    ]

    result = convert_entire_workflow_to_sql_tiles(
        actions, recommendations=load_recommendations()
    )

    meta = _tile(result, "Metadata")
    statements = [s.strip() for s in _statements(meta["sql"]).split(";") if s.strip()]
    assert statements[0].startswith("CREATE TABLE step_2 AS")
    assert statements[1].startswith("ALTER TABLE step_2")
    # The alter tile's output (what the next tile reads) is the altered copy.
    assert " ".join(statements[-1].split()) == "SELECT * FROM step_2"


@pytest.mark.parametrize(
    "body, match",
    [
        (
            "- {id: x, action-type: MergeJoin, directive: placement, value: v, why: w}",
            "action-type",
        ),
        ("- {id: x, directive: statement, value: UPSERT, why: w}", "UPSERT"),
        ("- {id: x, directive: placement, value: [1], why: w}", "placement"),
    ],
)
def test_invalid_rules_raise_naming_file_and_rule(tmp_path, body, match):
    project = _write(tmp_path / "bad.yaml", f"rules:\n  {body}\n")

    with pytest.raises(RecommendationConfigError, match=match) as exc:
        load_recommendations(project)

    assert "bad.yaml" in str(exc.value)
    assert "'x'" in str(exc.value)


def test_operation_match_is_case_insensitive(tmp_path):
    cfg = _write(
        tmp_path / "rec.yaml",
        "rules:\n  - {id: a, operation: JOIN, directive: placement, value: v, why: w}\n",
    )
    rules = load_recommendations(cfg, include_defaults=False)

    assert rules.resolve("MergeJoin", "join", "placement").id == "a"


# --- fan-out, citations, top-level validation ----------------------------------


def _run_in_sqlite(tiles: list[dict]) -> dict[str, list[str]]:
    """Execute each tile's SQL in order; a tile's last SELECT becomes its step table."""
    import sqlite3

    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE `src` (`x` INTEGER, `y` INTEGER)")
    con.execute("INSERT INTO `src` VALUES (1, 2)")
    columns: dict[str, list[str]] = {}
    for tile in tiles:
        statements = [s.strip() for s in tile["sql"].split(";") if s.strip()]
        body = [s for s in statements if not s.startswith("--")]
        # strip leading comment lines inside each statement
        body = [
            "\n".join(ln for ln in s.splitlines() if not ln.startswith("--")).strip()
            for s in statements
        ]
        body = [s for s in body if s]
        step = tile["step_name"]
        *setup, last = body
        for stmt in setup:
            con.execute(stmt)
        if not last.upper().startswith("CREATE"):
            if " ".join(last.split()).upper() == f"SELECT * FROM {step}".upper():
                pass  # alter tile: already materialised as the step table
            else:
                con.execute(f"CREATE TABLE {step} AS {last}")
        cur = con.execute(f"SELECT * FROM {step}")
        columns[step] = [d[0] for d in cur.description]
    return columns


def test_alter_does_not_mutate_a_shared_upstream_step():
    actions = [
        {"id": "1", "type": "LoadFromVault", "name": "src", "dataSourceId": "ds"},
        {
            "id": "2",
            "type": "Metadata",
            "name": "meta",
            "dependsOn": ["1"],
            "fields": [{"name": "x", "remove": True}],
        },
        {
            "id": "3",
            "type": "ExpressionEvaluator",
            "name": "calc",
            "dependsOn": ["1"],
            "expressions": [{"name": "z", "expression": "`x` * 2"}],
        },
    ]

    tiles = convert_entire_workflow_to_sql_tiles(
        actions, recommendations=load_recommendations()
    )
    columns = _run_in_sqlite(tiles)

    by_name = {t["tile_name"]: t["step_name"] for t in tiles}
    assert "x" not in columns[by_name["meta"]]
    assert "x" in columns[by_name["calc"]]
    assert "z" in columns[by_name["calc"]]


def test_citation_comment_cannot_break_statement_splitting(tmp_path):
    project = _write(
        tmp_path / "rec.yaml",
        """
rules:
  - id: semi
    operation: formula
    directive: rewrite_functions
    value: {IFNULL: NVL}
    why: "first; second\\nthird"
""",
    )

    result = convert_entire_workflow_to_sql_tiles(
        _formula_workflow(), recommendations=load_recommendations(project)
    )

    sql = _tile(result, "ExpressionEvaluator")["sql"]
    citation = next(ln for ln in sql.splitlines() if "[semi]" in ln)
    assert ";" not in citation
    assert all(
        ln.startswith("--")
        for ln in sql.splitlines()
        if "second" in ln or "third" in ln
    )
    assert sql.count(";") == 1


@pytest.mark.parametrize(
    "text, match",
    [
        ("rulez:\n  - {id: x}\n", "rulez"),
        ("version: 2\nrules: []\n", "version"),
    ],
)
def test_unknown_top_level_key_or_version_raises(tmp_path, text, match):
    project = _write(tmp_path / "bad.yaml", text)

    with pytest.raises(RecommendationConfigError, match=match) as exc:
        load_recommendations(project)

    assert "bad.yaml" in str(exc.value)
