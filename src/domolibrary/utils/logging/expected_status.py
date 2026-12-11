"""Mark HTTP statuses a route converts into a typed exception as expected.

Some routes treat a non-2xx status as a normal outcome: ``query_dataset_private``
turns a 404 into ``DatasetNotFoundError`` that its callers catch (Domo 404s the
query endpoint until a dataset finishes indexing). The lower layers cannot know
that, so each one logged the same 404 at ERROR (about five 2 KB blobs per poll).

``expected_statuses`` declares the statuses once, on the route. Every layer
beneath it (``get_data``, ``looper``, the ``log_call`` decorators) then logs a
matching status at DEBUG. Any other status, and any other exception, still logs
at ERROR. The exception itself is untouched: it still raises.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable
from contextvars import ContextVar
from typing import Any

__all__ = ["expected_statuses", "is_expected_status", "status_of_log_context"]

_expected: ContextVar[frozenset[int]] = ContextVar(
    "domolibrary_expected_statuses", default=frozenset()
)


def is_expected_status(status: Any) -> bool:
    """True when ``status`` was declared expected by an enclosing route call."""
    try:
        return int(status) in _expected.get()
    except (TypeError, ValueError):
        return False


def status_of_log_context(context: dict[str, Any]) -> int | None:
    """HTTP status carried by a ``log_call`` record: ``http_details`` or the raised exception."""
    http_details = context.get("http_details")
    status = getattr(http_details, "status_code", None)
    if status is None:
        status = getattr(context.get("exc_info"), "status", None)
    try:
        return int(status) if status is not None else None
    except (TypeError, ValueError):
        return None


def expected_statuses(*statuses: int | Iterable[int]) -> Callable:
    """Declare HTTP statuses a route expects, so they log at DEBUG instead of ERROR.

    Use it when a route turns a non-2xx status into a typed exception that its
    callers catch and act on. The standard case is polling: Domo answers 404 on
    the query endpoint until a new dataset finishes indexing, so a caller waiting
    on indexing sees several 404s that are not failures.

    What changes while the decorated route runs:

    - ``get_data`` and ``looper`` log a matching status at DEBUG.
    - ``log_call`` records for the route and everything under it that carry a
      matching status (from ``http_details`` or the raised exception's
      ``status``) drop from ERROR to DEBUG.

    What does not change:

    - The exception still raises, so callers still see the typed error.
    - Any other status, and any exception without a declared status, still logs
      at ERROR.

    Declarations nest and accumulate: a route called from a decorated route
    inherits that route's statuses and adds its own. The declaration lasts only
    for the call (it lives in a ``ContextVar``), so concurrent tasks do not leak
    it to each other.

    Apply it as the OUTERMOST decorator, outside ``log_call``, so the route's own
    log record is covered too::

        @expected_statuses(404)
        @gd.route_function
        @log_call(level_name="route")
        async def query_dataset_private(...): ...

    Declare only a status the route converts into an exception its callers
    handle. A status the caller cannot recover from should stay at ERROR.

    Args:
        *statuses: HTTP status codes, given as ints or as iterables of ints.

    Returns:
        A decorator for an async route function.
    """
    flat: set[int] = set()
    for item in statuses:
        if isinstance(item, int):
            flat.add(item)
        else:
            flat.update(int(i) for i in item)
    declared = frozenset(flat)

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            token = _expected.set(_expected.get() | declared)
            try:
                return await func(*args, **kwargs)
            finally:
                _expected.reset(token)

        return wrapper

    return decorator
