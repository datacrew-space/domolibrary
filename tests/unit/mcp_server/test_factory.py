"""Behavior tests for the MCP wrapper factory (signature synthesis + auth injection)."""

import inspect

from mcp.types import ToolAnnotations

from domolibrary.client.response import ResponseGetData
from domolibrary.mcp_server.factory import build_tool_fn, make_tool


async def _fake_target(
    auth,
    foo: str,
    bar: int = 3,
    *,
    return_raw: bool = False,
    debug_api: bool = False,
    debug_num_stacks_to_drop: int = 2,
    session=None,
    context=None,
    **context_kwargs,
):
    """Fake domolibrary callable."""
    return {"foo": foo, "bar": bar, "auth": auth}


async def _resolver(instance, bearer_token=None):
    return f"auth:{instance}"


def test_synthesized_signature_strips_plumbing_and_prepends_instance():
    fn = build_tool_fn(_fake_target, _resolver)
    sig = inspect.signature(fn)
    names = list(sig.parameters)

    assert names[0] == "instance"
    assert "foo" in names and "bar" in names
    for plumbing in (
        "auth",
        "return_raw",
        "debug_api",
        "debug_num_stacks_to_drop",
        "session",
        "context",
    ):
        assert plumbing not in names

    kinds = {p.kind for p in sig.parameters.values()}
    assert inspect.Parameter.VAR_KEYWORD not in kinds
    assert inspect.Parameter.VAR_POSITIONAL not in kinds
    assert sig.parameters["bar"].default == 3


async def test_wrapper_injects_resolved_auth_and_forwards_domain_params():
    captured = {}

    async def target(auth, foo, bar=3, *, return_raw=False, context=None, **ck):
        captured.update(auth=auth, foo=foo, bar=bar)
        return {"ok": True}

    async def resolver(instance, bearer_token=None):
        return f"AUTH::{instance}"

    fn = build_tool_fn(target, resolver)
    result = await fn(instance="sandbox-instance", foo="hello", bar=7)

    assert captured == {"auth": "AUTH::sandbox-instance", "foo": "hello", "bar": 7}
    assert result == {"ok": True}


async def test_wrapper_serializes_response_get_data_result():
    async def target(auth, **ck):
        return ResponseGetData(status=200, response={"x": 1}, is_success=True)

    fn = build_tool_fn(target, _resolver)
    assert await fn(instance="acme") == {"x": 1}


class _Ctx:
    async def info(self, *a, **k): ...
    async def debug(self, *a, **k): ...
    async def warning(self, *a, **k): ...
    async def error(self, *a, **k): ...


async def test_ctx_is_injected_into_targets_that_declare_it_and_hidden_from_schema():
    seen = {}

    async def target(auth, *, ctx=None, context=None, **ck):
        seen["ctx"] = ctx
        return {}

    fn = build_tool_fn(target, _resolver)
    # target's own ctx/context are stripped; only the wrapper's injected ctx remains
    assert list(inspect.signature(fn).parameters) == ["instance", "verbose", "ctx"]
    sentinel = _Ctx()
    await fn(instance="x", ctx=sentinel)
    assert seen["ctx"] is sentinel


async def test_verbose_true_propagates_debug_kwargs_and_attaches_logger():
    seen = {}

    async def target(auth, *, context=None, **ck):
        seen["context"] = context
        seen["ck"] = ck
        return {}

    fn = build_tool_fn(target, _resolver)
    await fn(instance="acme", verbose=True, ctx=_Ctx())

    assert seen["ck"].get("debug_api") is True
    assert seen["ck"].get("log_level") == "DEBUG"
    assert seen["context"].logger is not None


async def test_default_attaches_logger_without_debug_kwargs():
    seen = {}

    async def target(auth, *, context=None, **ck):
        seen["context"] = context
        seen["ck"] = ck
        return {}

    fn = build_tool_fn(target, _resolver)
    await fn(instance="acme", ctx=_Ctx())

    assert "debug_api" not in seen["ck"]
    assert "log_level" not in seen["ck"]
    assert seen["context"].logger is not None


def test_make_tool_returns_fastmcp_tool_excluding_plumbing_and_ctx():
    tool = make_tool(_fake_target, _resolver, name="do_thing")
    assert tool.name == "do_thing"

    props = tool.parameters.get("properties", {})
    assert {"instance", "foo", "bar"} <= set(props)
    for hidden in ("auth", "return_raw", "debug_api", "session", "context", "ctx"):
        assert hidden not in props


async def test_dc_token_extracted_from_ctx_and_passed_to_resolver():
    got = {}

    async def resolver(instance, bearer_token=None):
        got["token"] = bearer_token
        return

    async def target(auth, **ck):
        return {}

    class _Req:
        headers = {"authorization": "Bearer tok_abc123"}  # noqa: RUF012

    class _ReqCtx:
        request = _Req()

    class _CtxWithReq:
        request_context = _ReqCtx()

    fn = build_tool_fn(target, resolver)
    await fn(instance="x", ctx=_CtxWithReq())
    assert got["token"] == "tok_abc123"


def test_make_tool_carries_annotations():
    tool = make_tool(
        _fake_target,
        _resolver,
        name="ro",
        annotations=ToolAnnotations(readOnlyHint=True),
    )
    assert tool.annotations.readOnlyHint is True
