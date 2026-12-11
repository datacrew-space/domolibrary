"""Behavior tests for the dry-run-first bulk write workflow."""

import pytest

from domolibrary.base.exceptions import DomoError
from domolibrary.mcp_server.workflows import update_users_role
from domolibrary.routes import role as role_routes


class _Ctx:
    def __init__(self):
        self.progress = []
        self.infos = []

    async def report_progress(self, progress, total=None):
        self.progress.append((progress, total))

    async def info(self, message, *a, **k):
        self.infos.append(message)


async def test_dry_run_makes_no_mutating_calls(monkeypatch):
    calls = []

    async def fake_add(auth, role_id, user_ids, *, context=None, **k):
        calls.append((role_id, user_ids))

    monkeypatch.setattr(role_routes, "role_membership_add_users", fake_add)

    result = await update_users_role(
        auth=object(), user_ids=["u1", "u2"], target_role_id="2", dry_run=True
    )

    assert calls == []
    assert result["dry_run"] is True
    assert {t["user_id"] for t in result["targets"]} == {"u1", "u2"}


async def test_apply_calls_per_user_and_reports_progress(monkeypatch):
    calls = []

    async def fake_add(auth, role_id, user_ids, *, context=None, **k):
        calls.append(user_ids)

    monkeypatch.setattr(role_routes, "role_membership_add_users", fake_add)
    ctx = _Ctx()

    result = await update_users_role(
        auth=object(),
        user_ids=["u1", "u2"],
        target_role_id="2",
        dry_run=False,
        ctx=ctx,
    )

    assert len(calls) == 2
    assert all(r["success"] for r in result["results"])
    assert len(ctx.progress) == 2


async def test_apply_partial_failure_is_captured(monkeypatch):
    async def fake_add(auth, role_id, user_ids, *, context=None, **k):
        if user_ids == ["u2"]:
            raise DomoError(message="boom")

    monkeypatch.setattr(role_routes, "role_membership_add_users", fake_add)

    result = await update_users_role(
        auth=object(), user_ids=["u1", "u2"], target_role_id="2", dry_run=False
    )

    by_id = {r["user_id"]: r for r in result["results"]}
    assert by_id["u1"]["success"] is True
    assert by_id["u2"]["success"] is False
    assert by_id["u2"]["error"]


async def test_apply_unknown_error_propagates(monkeypatch):
    async def fake_add(auth, role_id, user_ids, *, context=None, **k):
        raise RuntimeError("a bug")

    monkeypatch.setattr(role_routes, "role_membership_add_users", fake_add)

    with pytest.raises(RuntimeError):
        await update_users_role(
            auth=object(), user_ids=["u1"], target_role_id="2", dry_run=False
        )
