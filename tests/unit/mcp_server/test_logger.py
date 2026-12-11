"""Behavior tests for the RouteContext logger sink + MCPContextLogger adapter."""

from domolibrary.client.context import RouteContext
from domolibrary.mcp_server.context_logger import MCPContextLogger


class _FakeCtx:
    def __init__(self):
        self.info_calls = []
        self.debug_calls = []
        self.warning_calls = []
        self.error_calls = []

    async def info(self, msg, *a, **k):
        self.info_calls.append(msg)

    async def debug(self, msg, *a, **k):
        self.debug_calls.append(msg)

    async def warning(self, msg, *a, **k):
        self.warning_calls.append(msg)

    async def error(self, msg, *a, **k):
        self.error_calls.append(msg)


def test_route_context_accepts_optional_logger():
    sentinel = object()
    assert RouteContext(logger=sentinel).logger is sentinel
    assert RouteContext().logger is None


async def test_mcp_context_logger_forwards_each_level():
    ctx = _FakeCtx()
    logger = MCPContextLogger(ctx)

    await logger.info("i")
    await logger.debug("d")
    await logger.warning("w")
    await logger.error("e")

    assert ctx.info_calls == ["i"]
    assert ctx.debug_calls == ["d"]
    assert ctx.warning_calls == ["w"]
    assert ctx.error_calls == ["e"]
