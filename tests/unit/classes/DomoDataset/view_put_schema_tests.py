"""Tests for build_view_put_schema — normalizes a schema/indexed GET response
into a payload the PUT /api/query/v1/views/{id} endpoint accepts.

The read endpoint is internally inconsistent for re-PUT:
- aggregated selectItem column names come back backticked (`` `Count Id` ``)
  while ``tables`` uses plain names (``Count Id``) -> "column names do not match"
- ``tables`` order differs from selectItems order
- joins omit ``type``; selectItems omit ``expression.type``; the mapping has
  only ``columnInfo`` (PUT wants where/having/calculated/remapped too)
"""

from __future__ import annotations

from domolibrary.classes.DomoDataset.view_definition import build_view_put_schema


def _get_response() -> dict:
    """Synthetic schema/indexed response with the read-shape inconsistencies."""
    return {
        "dataSourceId": "V1",
        "tables": [
            {
                "columns": [
                    {"name": "Name", "id": "Name", "type": "STRING"},
                    {"name": "Count Id", "id": "Count Id", "type": "LONG"},
                    {"name": "Id", "id": "Id", "type": "STRING"},
                ]
            }
        ],
        "viewTemplate": {
            "version": "jsql-linkeddataset",
            "fromItemInfo": {
                "mapping": {
                    "columnInfo": {
                        "Name": {
                            "formattedExpression": "`base`.`Name`",
                            "type": "STRING",
                        },
                        "Count Id": {
                            "formattedExpression": "COUNT(`Id`)",
                            "type": "LONG",
                        },
                        "Id": {"formattedExpression": "`base`.`Id`", "type": "STRING"},
                    }
                }
            },
            "select": {
                "@type": "SELECT",
                "selectBody": {
                    "@type": "PLAIN_SELECT",
                    "fromItem": {
                        "@type": "TABLE",
                        "name": "DS_BASE",
                        "alias": {"name": "base"},
                    },
                    "joins": [
                        {
                            "left": True,
                            "rightItem": {"@type": "TABLE", "name": "DS_JOIN"},
                            "onExpression": {"@type": "EQUALS_TO"},
                        }
                    ],
                    # order: Id, Name, `Count Id`  (differs from tables; backticked agg)
                    "selectItems": [
                        {
                            "@type": "SELECT_EXPRESSION_ITEM",
                            "expression": {
                                "@type": "COLUMN",
                                "table": {"name": "mapping"},
                                "columnName": "Id",
                            },
                        },
                        {
                            "@type": "SELECT_EXPRESSION_ITEM",
                            "expression": {
                                "@type": "COLUMN",
                                "table": {"name": "mapping"},
                                "columnName": "Name",
                            },
                        },
                        {
                            "@type": "SELECT_EXPRESSION_ITEM",
                            "expression": {
                                "@type": "COLUMN",
                                "table": {"name": "mapping"},
                                "columnName": "`Count Id`",
                            },
                        },
                    ],
                },
            },
        },
    }


def test_select_item_names_are_debackticked():
    out = build_view_put_schema(_get_response(), {"Base": "DS_BASE"})
    names = [
        si["expression"]["columnName"]
        for si in out["viewTemplate"]["select"]["selectBody"]["selectItems"]
    ]
    assert names == ["Id", "Name", "Count Id"]  # backticks stripped


def test_tables_reordered_to_match_select_items():
    out = build_view_put_schema(_get_response(), {})
    table_cols = [c["name"] for c in out["tables"][0]["columns"]]
    select_cols = [
        si["expression"]["columnName"]
        for si in out["viewTemplate"]["select"]["selectBody"]["selectItems"]
    ]
    assert table_cols == select_cols  # tables aligned to select order


def test_joins_and_select_items_typed():
    out = build_view_put_schema(_get_response(), {})
    sb = out["viewTemplate"]["select"]["selectBody"]
    assert sb["joins"][0]["type"] == "left"
    typed = {
        si["expression"]["columnName"]: si["expression"].get("type")
        for si in sb["selectItems"]
    }
    assert typed["Count Id"] == {"dataType": "LONG"}
    assert typed["Name"] == {"dataType": "STRING"}


def test_mapping_has_all_blocks():
    out = build_view_put_schema(_get_response(), {})
    mapping = out["viewTemplate"]["fromItemInfo"]["mapping"]
    for block in ("columnInfo", "where", "having", "calculated", "remapped"):
        assert block in mapping


def test_table_aliases_passed_through():
    out = build_view_put_schema(_get_response(), {"Base": "DS_BASE", "Join": "DS_JOIN"})
    assert out["tableAliases"] == {"Base": "DS_BASE", "Join": "DS_JOIN"}
    assert out["dataSourceId"] == "V1"
