"""Share and pace the requests of one lineage trace.

A trace reaches the same objects many times: every card on a page asks for the
same subscription, manifest and publisher entities. Inside a trace each read (a
``GET``, or a search that is a ``POST``) is sent once, and each instance gets a
few requests at a time.

Observed, unverified elsewhere: a publisher instance drops connections when a
page trace sends it hundreds of requests at once.
"""

from __future__ import annotations

__all__ = ["MAX_REQUESTS_PER_INSTANCE", "send_request", "within_trace"]

import asyncio
import functools
from collections import defaultdict
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import Any

import httpx

MAX_REQUESTS_PER_INSTANCE = 6

# A trace looks up the same page owners once for every card on a page.
_SEARCHES_BY_POST = frozenset({"/api/identity/v1/users/search"})


class _Trace:
    def __init__(self) -> None:
        self.responses: dict[tuple[str, str, str], httpx.Response] = {}
        self.reads: defaultdict[tuple[str, str, str], asyncio.Lock] = defaultdict(
            asyncio.Lock
        )
        self.slots: defaultdict[str, asyncio.Semaphore] = defaultdict(
            lambda: asyncio.Semaphore(MAX_REQUESTS_PER_INSTANCE)
        )

    async def send(
        self, session: httpx.AsyncClient, request: dict[str, Any]
    ) -> httpx.Response:
        url = httpx.URL(request["url"])
        slot = self.slots[url.host]
        method = request["method"].upper()

        if method != "GET" and url.path not in _SEARCHES_BY_POST:
            async with slot:
                return await session.request(**request)

        # The headers carry the credential, so two users never share a response.
        key = (
            request["url"],
            repr((request.get("params"), request.get("json"))),
            repr(sorted((request.get("headers") or {}).items())),
        )
        # Callers that ask while the request is in flight wait for its answer.
        async with self.reads[key]:
            if key in self.responses:
                return self.responses[key]
            async with slot:
                response = await session.request(**request)
            # A failure that may pass is asked again.
            if response.status_code < 500 and response.status_code != 429:
                self.responses[key] = response
            return response


_trace: ContextVar[_Trace | None] = ContextVar("domolibrary_trace", default=None)


async def send_request(
    session: httpx.AsyncClient, request: dict[str, Any]
) -> httpx.Response:
    """Send ``request``, sharing and pacing it when a trace is running."""
    trace = _trace.get()
    if trace is None:
        return await session.request(**request)
    return await trace.send(session, request)


def within_trace[**P, R](
    func: Callable[P, Awaitable[R]],
) -> Callable[P, Awaitable[R]]:
    """Run ``func`` as one trace, or as part of the trace already running.

    Nothing is kept once the outermost call returns. Tasks started inside it
    share its requests.
    """

    @functools.wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        if _trace.get() is not None:
            return await func(*args, **kwargs)
        token = _trace.set(_Trace())
        try:
            return await func(*args, **kwargs)
        finally:
            _trace.reset(token)

    return wrapper
