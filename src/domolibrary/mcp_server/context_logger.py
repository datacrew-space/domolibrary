"""Adapter that forwards domolibrary async log calls to a FastMCP Context.

Implements the ColoredLoggerProtocol surface (async info/warning/debug/error)
by delegating to ``ctx.*`` so a tool's logs stream to the calling MCP client
per-request (concurrency-safe — each request has its own Context).
"""

from __future__ import annotations

from typing import Any


class MCPContextLogger:
    """Async logger that forwards to a FastMCP Context's logging methods."""

    def __init__(self, ctx: Any):
        self._ctx = ctx

    async def info(self, message: str, *args: Any, **kwargs: Any) -> None:
        await self._ctx.info(message)

    async def debug(self, message: str, *args: Any, **kwargs: Any) -> None:
        await self._ctx.debug(message)

    async def warning(self, message: str, *args: Any, **kwargs: Any) -> None:
        await self._ctx.warning(message)

    async def error(self, message: str, *args: Any, **kwargs: Any) -> None:
        await self._ctx.error(message)
