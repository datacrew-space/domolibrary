"""Behavior tests for composite MCP workflows."""

from domolibrary.classes.DomoInstanceConfig.role import DomoRoles
from domolibrary.mcp_server.workflows import get_roles_with_membership


class _User:
    def __init__(self, uid, display_name):
        self.id = uid
        self.display_name = display_name


class _Role:
    def __init__(self, rid, name, members):
        self.id = rid
        self.name = name
        self._members = members
        self.seen_session = "unset"

    async def get_membership(self, *, context=None, **kwargs):
        self.seen_session = context.session if context else None
        return self._members


async def test_returns_each_role_with_its_members(monkeypatch):
    r1 = _Role("1", "Admin", [_User("u1", "Alice")])
    r2 = _Role("2", "Participant", [])

    async def fake_get(self, *, context=None, **kwargs):
        return [r1, r2]

    monkeypatch.setattr(DomoRoles, "get", fake_get)

    result = await get_roles_with_membership(auth=object())

    assert result == {
        "roles": [
            {
                "id": "1",
                "name": "Admin",
                "member_count": 1,
                "members": [{"id": "u1", "display_name": "Alice"}],
            },
            {"id": "2", "name": "Participant", "member_count": 0, "members": []},
        ]
    }


async def test_threads_one_session_across_subcalls(monkeypatch):
    captured = {}
    r1 = _Role("1", "Admin", [])

    async def fake_get(self, *, context=None, **kwargs):
        captured["get_session"] = context.session if context else None
        return [r1]

    monkeypatch.setattr(DomoRoles, "get", fake_get)

    await get_roles_with_membership(auth=object())

    assert captured["get_session"] is not None
    assert captured["get_session"] is r1.seen_session
