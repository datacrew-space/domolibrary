"""Behavior tests for the standalone domolibrary MCP server + get_user tool."""

from domolibrary.classes.DomoUser import DomoUser
from domolibrary.mcp_server.factory import make_tool
from domolibrary.mcp_server.server import build_server


async def _resolver(instance, bearer_token=None):
    return None


def test_get_user_tool_exposes_only_instance_and_user_id():
    tool = make_tool(DomoUser.get_by_id, _resolver, name="get_user")
    props = set(tool.parameters.get("properties", {}))

    assert "instance" in props
    assert "user_id" in props
    for hidden in (
        "auth",
        "cls",
        "return_raw",
        "debug_api",
        "session",
        "context",
        "ctx",
    ):
        assert hidden not in props


async def test_build_server_registers_get_user_tool():
    server = build_server(auth_resolver=_resolver)
    names = {t.name for t in await server.list_tools()}
    assert "get_user" in names


async def test_build_server_registers_discovery_tool():
    server = build_server(auth_resolver=_resolver)
    names = {t.name for t in await server.list_tools()}
    assert "list_my_domo_instances" in names


async def test_build_server_registers_roles_membership_workflow():
    server = build_server(auth_resolver=_resolver)
    names = {t.name for t in await server.list_tools()}
    assert "get_roles_with_membership" in names


async def test_build_server_auto_registers_entity_factories():
    server = build_server(auth_resolver=_resolver)
    names = {t.name for t in await server.list_tools()}
    assert "role_get_by_id" in names
    assert "group_get_by_id" in names


async def test_build_server_registers_disclosure_meta_tools():
    server = build_server(auth_resolver=_resolver)
    names = {t.name for t in await server.list_tools()}
    assert {"list_domo_capabilities", "reveal_toolset"} <= names


async def test_primary_only_hides_secondary_tools_by_default():
    server = build_server(auth_resolver=_resolver, primary_only=True)
    names = {t.name for t in await server.list_tools()}
    # primary stays visible; secondary entity factories are hidden until revealed
    assert "get_roles_with_membership" in names
    assert "list_domo_capabilities" in names
    assert "role_get_by_id" not in names
