"""Behavior tests for the MCP result serializer (to_mcp_json)."""

from dataclasses import dataclass

from domolibrary.base.entities import DomoEntity
from domolibrary.client.response import ResponseGetData
from domolibrary.mcp_server.serialize import to_mcp_json


@dataclass
class _FakeEntity(DomoEntity):
    entity_type = "FAKE_SERIALIZE"

    @property
    def display_url(self):
        return ""

    @classmethod
    def from_dict(cls, auth, obj):
        return cls(auth=auth, id=str(obj.get("id")), raw=obj)

    @classmethod
    async def get_by_id(cls, auth, **kwargs):
        return None

    @classmethod
    async def get_entity_by_id(cls, entity_id, auth, **kwargs):
        return None


def test_response_get_data_returns_its_response_payload():
    rgd = ResponseGetData(status=200, response={"id": "1"}, is_success=True)
    assert to_mcp_json(rgd) == {"id": "1"}


def test_object_with_to_mcp_method_is_honored():
    class Curated:
        def to_mcp(self):
            return {"curated": True}

    assert to_mcp_json(Curated()) == {"curated": True}


def test_domo_entity_serializes_to_its_raw_payload():
    entity = _FakeEntity(auth=None, id="42", raw={"id": "42", "name": "Acme"})
    assert to_mcp_json(entity) == {"id": "42", "name": "Acme"}


def test_list_is_serialized_element_wise():
    items = [
        ResponseGetData(status=200, response={"a": 1}, is_success=True),
        _FakeEntity(auth=None, id="9", raw={"b": 2}),
    ]
    assert to_mcp_json(items) == [{"a": 1}, {"b": 2}]


def test_plain_dataclass_dumps_to_field_dict():
    @dataclass
    class Point:
        x: int
        y: int

    assert to_mcp_json(Point(x=1, y=2)) == {"x": 1, "y": 2}


def test_plain_dataclass_drops_non_json_safe_fields():
    class _Conn:  # not JSON-serializable, no to_mcp / str contract
        pass

    @dataclass
    class Holder:
        name: str
        conn: object

    assert to_mcp_json(Holder(name="acme", conn=_Conn())) == {"name": "acme"}


def test_unknown_object_falls_back_to_str():
    class Weird:
        def __str__(self):
            return "weird!"

    assert to_mcp_json(Weird()) == "weird!"
