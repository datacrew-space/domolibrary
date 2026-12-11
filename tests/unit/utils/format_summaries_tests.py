"""format_item / format_lineage_summary return strings instead of printing."""

from types import SimpleNamespace

from onepasswordconnectsdk.models import Field, Item

from domolibrary.integrations.auth.onepassword import format_item
from domolibrary.integrations.graphs.mermaid.mermaid_diagram import MermaidDiagram


def _item() -> Item:
    return Item(
        title="sdk_instance",
        category="LOGIN",
        tags=["a", "b"],
        fields=[
            Field(label="user", type="STRING", purpose="USERNAME", value="alice"),
            Field(label="pw", type="CONCEALED", purpose="PASSWORD", value="hunter2"),
        ],
    )


def test_format_item_hides_password_and_prints_nothing(capsys):
    text = format_item(_item(), show_fields=True)

    assert "Item: sdk_instance" in text
    assert "Tags: a, b" in text
    assert "user (STRING): alice" in text
    assert "hunter2" not in text
    assert "[HIDDEN" in text
    assert capsys.readouterr().out == ""


def test_format_item_reveals_password_only_on_request():
    assert "pw (CONCEALED): hunter2" in format_item(
        _item(), show_fields=True, show_secrets=True
    )


def test_format_item_without_fields_stops_at_header():
    assert "Fields:" not in format_item(_item())


def test_format_lineage_summary_returns_counts_and_prints_nothing(capsys):
    lineage = [
        SimpleNamespace(type="DATA_SOURCE", id="1", entity=None, dependencies=[1, 2]),
        SimpleNamespace(type="DATA_SOURCE", id="2", entity=None),
        SimpleNamespace(type="CARD", id="3", entity=None, dependents=[1]),
    ]
    diagram = MermaidDiagram(entity_type="CARD", entity_id="9")

    text = diagram.format_lineage_summary(lineage)

    assert "Total lineage items: 3" in text
    assert "DATA_SOURCE: 2" in text
    assert "CARD: 1" in text
    assert "Dependencies: 2" in text
    assert "Dependents: 1" in text
    assert capsys.readouterr().out == ""


def test_format_lineage_summary_empty():
    assert "No lineage items found." in MermaidDiagram().format_lineage_summary([])
