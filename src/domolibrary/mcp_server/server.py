"""Standalone domolibrary FastMCP v3 server.

Builds a FastMCP server whose tools are domolibrary callables wrapped by the
generic factory. Auth is supplied by an injected resolver (default: env-based
single-instance). Run with: `uv run python -m domolibrary.mcp_server.server`.
"""

from __future__ import annotations

from fastmcp import FastMCP
from fastmcp.tools import Tool
from mcp.types import ToolAnnotations

from ..classes.DomoGroup.core import DomoGroup
from ..classes.DomoInstanceConfig.role import DomoRole
from ..classes.DomoUser import DomoUser
from .disclosure import (
    apply_primary_only,
    build_capabilities_catalog,
    make_list_capabilities,
    make_reveal_toolset,
)
from .factory import AuthResolver, make_tool
from .instances import list_my_domo_instances, load_env_registry
from .registry import register_entity_class
from .resolvers import env_auth_resolver
from .workflows import get_roles_with_membership, update_users_role

# Entity classes whose classmethod factories are auto-registered (secondary tier).
# write-classified factories get a non-read-only annotation.
_AUTO_ENTITIES = [
    (DomoRole, "role", {"create": {"classification": "write"}}),
    (
        DomoGroup,
        "group",
        {
            "create_from_name": {"classification": "write"},
            # Stub that always raises NotImplementedError; see the docs tool table.
            "create": {"not_implemented": True},
        },
    ),
]


def _list_instances() -> list[dict]:
    """List the Domo instances you can target (slug, display name, aliases)."""
    return list_my_domo_instances(load_env_registry())


def build_server(
    auth_resolver: AuthResolver = env_auth_resolver,
    *,
    primary_only: bool = False,
    auth=None,
) -> FastMCP:
    """Construct the domolibrary MCP server with the injected auth resolver.

    primary_only=True advertises only the primary tier by default (the disclosure
    posture for deployment); secondary tools stay registered and are revealed
    per-session via reveal_toolset. `auth` is a FastMCP auth provider (e.g.
    JWTVerifier) for token validation at the server boundary.
    """
    mcp = FastMCP(name="domolibrary", auth=auth)
    tools: list = []

    def _reg(tool):
        tools.append(tool)
        mcp.add_tool(tool)

    _reg(
        make_tool(
            DomoUser.get_by_id,
            auth_resolver,
            name="get_user",
            tags={"user", "primary"},
            annotations=ToolAnnotations(readOnlyHint=True),
        )
    )
    _reg(
        make_tool(
            get_roles_with_membership,
            auth_resolver,
            name="get_roles_with_membership",
            tags={"role", "primary"},
            annotations=ToolAnnotations(readOnlyHint=True),
        )
    )
    _reg(
        make_tool(
            update_users_role,
            auth_resolver,
            name="update_users_role",
            tags={"user", "primary"},
            annotations=ToolAnnotations(destructiveHint=True),
        )
    )
    # Auto-register entity classmethod factories (comprehensive coverage, secondary tier).
    for cls, tag, manifest in _AUTO_ENTITIES:
        tools.extend(
            register_entity_class(mcp, cls, auth_resolver, tag=tag, manifest=manifest)
        )

    # Meta tools (always primary). Catalog captured over the full tool set so it
    # advertises every class regardless of later visibility filtering.
    catalog = build_capabilities_catalog(tools)
    _reg(
        Tool.from_function(
            _list_instances, name="list_my_domo_instances", tags={"meta", "primary"}
        )
    )
    _reg(
        Tool.from_function(
            make_list_capabilities(catalog),
            name="list_domo_capabilities",
            tags={"meta", "primary"},
        )
    )
    _reg(
        Tool.from_function(
            make_reveal_toolset(tools), name="reveal_toolset", tags={"meta", "primary"}
        )
    )

    if primary_only:
        apply_primary_only(mcp)
    return mcp


mcp = build_server()


if __name__ == "__main__":
    mcp.run()
