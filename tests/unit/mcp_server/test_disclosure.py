"""Behavior tests for the tool-disclosure layer (advertise sets, reveal on demand)."""

from domolibrary.mcp_server.disclosure import (
    build_capabilities_catalog,
    make_reveal_toolset,
)


class _Tool:
    def __init__(self, name, tags):
        self.name = name
        self.tags = set(tags)


class _Ctx:
    def __init__(self):
        self.enabled = []

    async def enable_components(self, *, tags=None, **kwargs):
        self.enabled.append(tags)


def test_catalog_groups_by_class_tag_excluding_tier_and_meta():
    tools = [
        _Tool("get_user", {"user", "primary"}),
        _Tool("user_get_by_id", {"user", "secondary"}),
        _Tool("codeengine_get_by_id", {"codeengine", "secondary"}),
        _Tool("list_domo_capabilities", {"meta", "primary"}),
    ]
    catalog = {c["class"]: c for c in build_capabilities_catalog(tools)}

    assert set(catalog) == {"user", "codeengine"}  # tier/meta tags excluded
    assert catalog["user"]["tool_count"] == 2
    assert "codeengine_get_by_id" in catalog["codeengine"]["tools"]


async def test_reveal_toolset_enables_tag_and_returns_revealed_names():
    tools = [
        _Tool("codeengine_get_by_id", {"codeengine", "secondary"}),
        _Tool("codeengine_create", {"codeengine", "secondary"}),
        _Tool("get_user", {"user", "primary"}),
    ]
    reveal = make_reveal_toolset(tools)
    ctx = _Ctx()

    result = await reveal("codeengine", ctx)

    assert {"codeengine"} in ctx.enabled
    assert sorted(result["revealed"]) == ["codeengine_create", "codeengine_get_by_id"]
