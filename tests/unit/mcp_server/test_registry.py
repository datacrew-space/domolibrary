"""Behavior tests for auto-registration of domolibrary entry points."""

from mcp.types import ToolAnnotations

from domolibrary.classes.DomoUser import DomoUser
from domolibrary.mcp_server.registry import (
    discover_classmethod_tools,
    register_entity_class,
)


async def _resolver(instance, bearer_token=None):
    return None


class _FakeMcp:
    def __init__(self):
        self.tools = []

    def add_tool(self, tool):
        self.tools.append(tool)


def test_discovers_async_classmethod_factories_only():
    names = {name for name, _ in discover_classmethod_tools(DomoUser)}
    assert "get_by_id" in names  # async classmethod taking auth
    assert "get_role" not in names  # bound instance method (has self)
    assert "from_dict" not in names  # classmethod but not async


def test_register_entity_class_tags_by_class():
    mcp = _FakeMcp()
    register_entity_class(mcp, DomoUser, _resolver, tag="user")
    by_name = {t.name: t for t in mcp.tools}

    assert "user_get_by_id" in by_name
    assert "user" in by_name["user_get_by_id"].tags


def test_manifest_exclude_skips_a_non_denylisted_method():
    mcp = _FakeMcp()
    register_entity_class(
        mcp, DomoUser, _resolver, tag="user", manifest={"get_by_id": {"exclude": True}}
    )
    assert not any(t.name == "user_get_by_id" for t in mcp.tools)


def test_classification_destructive_sets_annotation():
    mcp = _FakeMcp()
    register_entity_class(
        mcp,
        DomoUser,
        _resolver,
        tag="user",
        manifest={"get_by_id": {"classification": "destructive"}},
    )
    tool = next(t for t in mcp.tools if t.name == "user_get_by_id")
    assert isinstance(tool.annotations, ToolAnnotations)
    assert tool.annotations.destructiveHint is True
