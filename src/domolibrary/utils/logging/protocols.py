"""Protocol types for logging interfaces used across the library."""

from __future__ import annotations

from typing import Any, Protocol


class ColoredLoggerProtocol(Protocol):
    """Async logger interface used by domolibrary."""

    async def info(self, message: str, *args: Any, **kwargs: Any) -> Any: ...

    async def warning(self, message: str, *args: Any, **kwargs: Any) -> Any: ...

    async def debug(self, message: str, *args: Any, **kwargs: Any) -> Any: ...

    async def error(self, message: str, *args: Any, **kwargs: Any) -> Any: ...
