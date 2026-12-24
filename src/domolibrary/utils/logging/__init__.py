"""
Logging utilities for domolibrary.

This module provides custom logging processors and utilities specifically designed
for domolibrary components, keeping the codebase clean and organized.

Pick the tool by what you need:

- ``get_colored_logger()``: the shared logger. Level methods are coroutines, so
  ``await logger.info(...)``.
- ``log_call``: decorator that logs a function's call, result and failure.
- ``set_domolibrary_logger()``: configure once at a script's entry point.
- ``flush_logs()``: write buffered records now. A script that exits right after
  a call otherwise prints nothing (``async with`` on a ``DomoAuth`` does it on exit).
- ``expected_statuses(...)``: declare HTTP statuses a route expects (for example
  404 while a dataset indexes) so they log at DEBUG, not ERROR.
- ``DOMOLIBRARY_LOG_STREAM`` (env var): ``stderr`` or a file path moves library logs
  off stdout so a script's own output stays parseable.
"""
