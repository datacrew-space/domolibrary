import types

import pytest

from domolibrary.classes.DomoGroup.core import DomoGroup, DomoGroups
from domolibrary.routes import group as group_routes


def _fake_response(**kwargs):
    defaults = {"is_success": True, "status": 200, "response": {}}
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_entity_instance_method_propagates_cache_flags(monkeypatch):
    """Ensure entity methods keep cache controls when building context."""
    captured_context = {}

    async def fake_update_group(*_, context, **__):
        captured_context["context"] = context
        return _fake_response()

    monkeypatch.setattr(group_routes, "update_group", fake_update_group)

    fake_auth = types.SimpleNamespace(domo_instance="test-instance")
    group = DomoGroup(auth=fake_auth, id="123", raw={})

    await group.update_metadata(
        group_name="New Name",
        return_raw=True,
        cache_responses=True,
        invalidate_cache=True,
    )

    context = captured_context["context"]
    assert context.cache_responses is True
    assert context.invalidate_cache is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_manager_methods_share_cache_configuration(monkeypatch):
    """Verify manager helpers pass cache settings to every route call."""
    contexts = []

    async def fake_toggle(*_, context, **__):
        contexts.append(context)
        return _fake_response(response={"value": False})

    async def fake_get_all_groups(*_, context, **__):
        contexts.append(context)
        return _fake_response(response=[])

    monkeypatch.setattr(group_routes, "toggle_system_group_visibility", fake_toggle)
    monkeypatch.setattr(group_routes, "get_all_groups", fake_get_all_groups)

    fake_auth = types.SimpleNamespace(domo_instance="test-instance")
    manager = DomoGroups(auth=fake_auth)
    manager.is_hide_system_groups = False

    cache_config = {"cache_size": 5}

    await manager.get(
        is_hide_system_groups=True,
        return_raw=True,
        cache_responses=True,
        cache_config=cache_config,
    )

    assert contexts, "Expected both route calls to capture a context"
    for ctx in contexts:
        assert ctx.cache_responses is True
        assert ctx.cache_config == cache_config
