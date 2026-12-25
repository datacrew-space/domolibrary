"""
Colored logger wrapper that automatically applies colors to log levels.

This module provides a ColoredLogger class that wraps crew_logger and automatically
applies appropriate colors to different log levels for better visual distinction
in console output.

## Quick Start for Users and AI Agents

**Standard Usage (Recommended)**:
```python
from domolibrary.utils.logging.colored_logger import get_colored_logger

# Get a logger with default settings (INFO level, colored output)
logger = get_colored_logger()

# Use in async functions
await logger.info("Operation completed")
await logger.warning("This might be a problem")
await logger.error("Something went wrong")
```

**Configuration for Scripts/Notebooks**:
```python
from domolibrary.utils.logging.colored_logger import set_domolibrary_logger

# Configure logger with custom settings
logger = set_domolibrary_logger(
    app_name="my_script",
    min_level="DEBUG",  # Show DEBUG, INFO, WARNING, ERROR, CRITICAL
    set_as_global=True,  # Make this the global logger for all modules
)
```

**Adjust Level Dynamically**:
```python
# Show more verbose output
logger.set_level("DEBUG")

# Show only warnings and errors
logger.set_level("WARNING")

# Check current level
current_level = logger.get_level()  # Returns 'DEBUG', 'INFO', etc.
```

**For Route Functions (API calls)**:
```python
from domolibrary.utils.logging.colored_logger import log_call, LogDecoratorConfig

@log_call(
    level_name="route",
    config=LogDecoratorConfig(
        entity_extractor=DomoEntityExtractor(),
        result_processor=DomoEntityResultProcessor(),
    ),
)
async def my_route_function(auth, **kwargs):
    # Function automatically logs entry/exit with colored output
    pass
```

**Level Hierarchy**:
- DEBUG (10) - Most verbose, shows everything
- INFO (20) - Normal operations (default)
- WARNING (30) - Warning messages only
- ERROR (40) - Error messages only
- CRITICAL (50) - Most severe only

**Important Notes**:
- ALWAYS import from `domolibrary.utils.logging`, NEVER from crew_logger directly
- NEVER import `crew_logger` in domolibrary code
- Logger methods are async: use `await logger.info()`, not `logger.info()`
- Use `set_domolibrary_logger()` at script entry points for global configuration
- Use `get_colored_logger()` within modules for local logger instances
"""

import contextlib
import inspect
import os
import sys
import weakref
from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from typing import Any

from crew_logger import (
    ConsoleLogConfig,
    CrewLogger,
    DatadogLogConfig,
    MultiHandlerLogConfig,
    get_logger,
    set_global_logger,
)
from crew_logger.client.enums import LogLevel
from crew_logger.configs.multi_handler import HandlerConfig
from crew_logger.decorators import log_function_call

from .expected_status import is_expected_status, status_of_log_context

# Backwards-compatibility alias (crew_logger renamed Logger → CrewLogger in 1.3.0)
Logger = CrewLogger


LOG_STREAM_ENV = "DOMOLIBRARY_LOG_STREAM"


class LogStreamConfigError(ValueError):
    """``DOMOLIBRARY_LOG_STREAM`` names a destination that cannot be written."""

    def __init__(self, target: str, reason: str) -> None:
        super().__init__(
            f"{LOG_STREAM_ENV}={target!r} cannot be used as a log destination: {reason}"
        )
        self.target = target


def _log_stream_destination() -> str | None:
    """Where ``DOMOLIBRARY_LOG_STREAM`` sends logs: a writable path, or None for stdout.

    Raises:
        LogStreamConfigError: the destination cannot be opened for appending.
    """
    target = os.environ.get(LOG_STREAM_ENV, "").strip()
    if not target or target.lower() == "stdout":
        return None
    destination = "/dev/stderr" if target.lower() == "stderr" else target
    try:
        with open(destination, "a", encoding="utf-8"):
            pass
    except OSError as e:
        raise LogStreamConfigError(target, str(e)) from e
    return destination


def _console_config(level: LogLevel) -> ConsoleLogConfig:
    """The console handler config, honouring ``DOMOLIBRARY_LOG_STREAM``.

    Every place domolibrary builds a console handler goes through here, so the
    stream choice and the requested level agree on every construction path.
    crew_logger's console handler ``print``s to stdout; with the variable set the same
    text lines go to stderr or a file instead.
    """
    destination = _log_stream_destination()
    if destination is None:
        return ConsoleLogConfig(level=level)
    return ConsoleLogConfig(
        level=level, output_mode="file", destination=destination, format="text"
    )


# Set once domolibrary has installed the DOMOLIBRARY_LOG_STREAM logger as crew_logger's global.
_stream_logger_installed = False


def _install_stream_logger(app_name: str) -> None:
    """Install a stream-configured global logger the first time one is needed.

    With ``DOMOLIBRARY_LOG_STREAM`` set, domolibrary owns the default global logger:
    it is installed once, before crew_logger's stdout default can be created. A host app
    that wants its own logger calls ``set_global_logger`` afterwards.
    """
    global _stream_logger_installed
    if _stream_logger_installed or _log_stream_destination() is None:
        return
    set_global_logger(
        CrewLogger(config=_console_config(LogLevel.INFO), app_name=app_name)
    )
    _stream_logger_installed = True


def _get_global_logger(app_name: str = "domolibrary") -> CrewLogger:
    """Return the current global crew_logger instance.

    Uses crew_logger's public ``get_logger`` API, which returns the existing
    global logger or initializes a default one when needed.
    """
    # A bad DOMOLIBRARY_LOG_STREAM raises here. crew_logger itself skips a handler it
    # cannot open (for example an unwritable /logs) and says so on stderr.
    _install_stream_logger(app_name)
    return get_logger(app_name=app_name)


__all__ = [
    "ColoredLogger",
    "LogDecoratorConfig",
    "LogStreamConfigError",
    "Logger",
    "flush_logs",
    "get_colored_logger",
    "log_call",
    "set_domolibrary_logger",
]

# Registry of all ColoredLogger instances for level synchronization
# Uses weak references so loggers can be garbage collected
_colored_logger_registry: list[weakref.ref] = []


def _update_all_loggers_level(level: str):
    """Update the log level on all registered ColoredLogger instances.

    This is called by set_domolibrary_logger to ensure all module-level
    loggers that were created before the global logger was configured
    get their levels updated.
    """
    global _colored_logger_registry
    # Clean up dead references and update live ones
    live_refs = []
    for ref in _colored_logger_registry:
        logger = ref()
        if logger is not None:
            live_refs.append(ref)
            with contextlib.suppress(AttributeError, ValueError):
                logger.set_level(level)
    _colored_logger_registry = live_refs


def _register_colored_logger(logger: "ColoredLogger"):
    """Register a ColoredLogger instance for level synchronization."""
    _colored_logger_registry.append(weakref.ref(logger))


# ANSI color codes mapping
_COLOR_CODES = {
    "black": "\033[30m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "white": "\033[37m",
    "bold_black": "\033[1;30m",
    "bold_red": "\033[1;31m",
    "bold_green": "\033[1;32m",
    "bold_yellow": "\033[1;33m",
    "bold_blue": "\033[1;34m",
    "bold_magenta": "\033[1;35m",
    "bold_cyan": "\033[1;36m",
    "bold_white": "\033[1;37m",
    "reset": "\033[0m",
}


def colorize(message: str, color: str | None = None) -> str:
    """
    Apply ANSI color codes to a message.

    Args:
        message: The message to colorize
        color: Color name (e.g., 'red', 'green', 'cyan', 'bold_red')

    Returns:
        Colorized message string
    """
    if not color:
        return message

    color_code = _COLOR_CODES.get(color.lower())
    if color_code:
        return f"{color_code}{message}{_COLOR_CODES['reset']}"

    return message


class _ExpectedStatusLogger:
    """Logger proxy for ``log_call``: demotes ERROR to DEBUG for expected statuses.

    See ``expected_status.expected_statuses``. Everything else is delegated.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def log(self, level: Any, message: str, **context: Any) -> bool:
        """Forward to the wrapped logger, demoting an expected-status ERROR to DEBUG."""
        level = self._demote(level, context)
        return await self._inner.log(level, message, **context)

    def log_sync(self, level: Any, message: str, **context: Any) -> None:
        """Sync counterpart of `log`; ``log_call`` uses it for sync functions."""
        self._inner.log_sync(self._demote(level, context), message, **context)

    @staticmethod
    def _demote(level: Any, context: dict[str, Any]) -> Any:
        if level == LogLevel.ERROR and is_expected_status(
            status_of_log_context(context)
        ):
            return LogLevel.DEBUG
        return level

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def _expected_status_logger() -> _ExpectedStatusLogger:
    return _ExpectedStatusLogger(_get_global_logger())


# domolibrary's own two-field LogDecoratorConfig. crew_logger has a fuller class
# of the same name; this one is what domolibrary's public API exposes.
@dataclass
class LogDecoratorConfig:
    """Compatibility shim for LogDecoratorConfig."""

    entity_extractor: Any = None
    result_processor: Any = None


def log_call(  # noqa: C901
    action_name: str | None = None,
    level_name: str | None = None,
    config: Any = None,
    color: str | None = None,
    logger: CrewLogger | None = None,
    log_level: str | None = None,
    **kwargs: Any,
) -> Callable:
    """
    log_call decorator wrapping crew_logger's log_function_call.

    Maps the parameters to the log_function_call API.
    Also filters out 'logger' parameter that log_function_call injects.

    Note: Route functions (level_name='route') default to DEBUG level for API operations.
    Business logic decisions should use INFO level explicitly in method implementations.
    """
    # Map parameters to the log_function_call API
    decorator_kwargs = {
        "action_name": action_name,
        "logger": logger,
    }

    # Map log_level if provided, defaulting route/auth functions to DEBUG
    if log_level:
        with contextlib.suppress(KeyError, AttributeError):
            decorator_kwargs["log_level"] = LogLevel[log_level.upper()]
    elif level_name in {"route", "auth"}:
        # Default route/auth functions to DEBUG level for API operations

        with contextlib.suppress(KeyError, AttributeError):
            decorator_kwargs["log_level"] = LogLevel.DEBUG

    if logger is None:
        decorator_kwargs["logger_getter"] = _expected_status_logger

    # Remove None values
    decorator_kwargs = {k: v for k, v in decorator_kwargs.items() if v is not None}

    # Apply the decorator
    decorated_func = log_function_call(**decorator_kwargs)

    # Wrap to filter out 'logger' parameter and handle dynamic log_level from context
    def wrapper(func: Callable) -> Callable:  # noqa: C901
        # Get the function signature to check if it accepts 'logger' or 'context'
        sig = inspect.signature(func)
        accepts_logger = "logger" in sig.parameters
        accepts_context = "context" in sig.parameters or any(
            param.kind == inspect.Parameter.VAR_KEYWORD
            for param in sig.parameters.values()
        )

        # If function doesn't accept logger, wrap it first to filter out logger
        # Also handle dynamic log_level from context
        if not accepts_logger or accepts_context:
            if inspect.iscoroutinefunction(func):

                @wraps(func)
                async def func_wrapper(*args, **kwargs):  # noqa: C901
                    # Extract log_level from context if available
                    context = kwargs.get("context")
                    dynamic_log_level = None
                    if context and hasattr(context, "log_level") and context.log_level:
                        dynamic_log_level = context.log_level

                    # If we have a dynamic log_level, temporarily set it on the logger
                    logger = kwargs.get("logger")
                    original_level = None
                    if logger and dynamic_log_level:
                        try:
                            # Convert to string if it's a LogLevel enum
                            if hasattr(dynamic_log_level, "name"):
                                log_level_str = dynamic_log_level.name
                            elif isinstance(dynamic_log_level, str):
                                log_level_str = dynamic_log_level.upper()
                            else:
                                log_level_str = str(dynamic_log_level).upper()

                            # Store original level and set new level
                            if hasattr(logger, "set_level"):
                                # Get current level before changing
                                if hasattr(logger, "get_level"):
                                    original_level = logger.get_level()
                                elif hasattr(logger, "_min_level"):
                                    # For ColoredLogger, map numeric level back to string
                                    level_map = {
                                        10: "DEBUG",
                                        20: "INFO",
                                        30: "WARNING",
                                        40: "ERROR",
                                        50: "CRITICAL",
                                    }
                                    original_level = level_map.get(
                                        logger._min_level, "INFO"
                                    )

                                # Set the new level
                                logger.set_level(log_level_str)
                            elif hasattr(logger, "_logger") and hasattr(
                                logger._logger, "set_level"
                            ):
                                # For ColoredLogger wrapper, set on underlying logger
                                if hasattr(logger._logger, "get_level"):
                                    original_level = logger._logger.get_level()
                                logger._logger.set_level(log_level_str)
                        except (KeyError, AttributeError, TypeError, ValueError):
                            # If log_level conversion fails, continue without changing level
                            pass

                    # Remove logger if function doesn't accept it
                    if not accepts_logger:
                        kwargs.pop("logger", None)

                    try:
                        result = await func(*args, **kwargs)
                    finally:
                        # Restore original log level if we changed it
                        if logger and original_level is not None:
                            try:
                                if hasattr(logger, "set_level"):
                                    logger.set_level(original_level)
                                elif hasattr(logger, "_logger") and hasattr(
                                    logger._logger, "set_level"
                                ):
                                    logger._logger.set_level(original_level)
                            except (AttributeError, TypeError, ValueError):
                                pass

                    return result

                func_to_decorate = func_wrapper
            else:

                @wraps(func)
                def func_wrapper(*args, **kwargs):  # noqa: C901
                    # Extract log_level from context if available
                    context = kwargs.get("context")
                    dynamic_log_level = None
                    if context and hasattr(context, "log_level") and context.log_level:
                        dynamic_log_level = context.log_level

                    # If we have a dynamic log_level, temporarily set it on the logger
                    logger = kwargs.get("logger")
                    original_level = None
                    if logger and dynamic_log_level:
                        try:
                            # Convert to string if it's a LogLevel enum
                            if hasattr(dynamic_log_level, "name"):
                                log_level_str = dynamic_log_level.name
                            elif isinstance(dynamic_log_level, str):
                                log_level_str = dynamic_log_level.upper()
                            else:
                                log_level_str = str(dynamic_log_level).upper()

                            # Store original level and set new level
                            if hasattr(logger, "set_level"):
                                # Get current level before changing
                                if hasattr(logger, "get_level"):
                                    original_level = logger.get_level()
                                elif hasattr(logger, "_min_level"):
                                    # For ColoredLogger, map numeric level back to string
                                    level_map = {
                                        10: "DEBUG",
                                        20: "INFO",
                                        30: "WARNING",
                                        40: "ERROR",
                                        50: "CRITICAL",
                                    }
                                    original_level = level_map.get(
                                        logger._min_level, "INFO"
                                    )

                                # Set the new level
                                logger.set_level(log_level_str)
                            elif hasattr(logger, "_logger") and hasattr(
                                logger._logger, "set_level"
                            ):
                                # For ColoredLogger wrapper, set on underlying logger
                                if hasattr(logger._logger, "get_level"):
                                    original_level = logger._logger.get_level()
                                logger._logger.set_level(log_level_str)
                        except (KeyError, AttributeError, TypeError, ValueError):
                            # If log_level conversion fails, continue without changing level
                            pass

                    # Remove logger if function doesn't accept it
                    if not accepts_logger:
                        kwargs.pop("logger", None)

                    try:
                        result = func(*args, **kwargs)
                    finally:
                        # Restore original log level if we changed it
                        if logger and original_level is not None:
                            try:
                                if hasattr(logger, "set_level"):
                                    logger.set_level(original_level)
                                elif hasattr(logger, "_logger") and hasattr(
                                    logger._logger, "set_level"
                                ):
                                    logger._logger.set_level(original_level)
                            except (AttributeError, TypeError, ValueError):
                                pass

                    return result

                func_to_decorate = func_wrapper
        else:
            func_to_decorate = func

        # Apply the log_function_call decorator to the (possibly wrapped) function
        inner = decorated_func(func_to_decorate)

        # Per-layer logging: when context.is_log_<layer> is False, skip decorator logging
        _level_name = level_name
        _LAYER_ATTR = {
            "client": "is_log_client",
            "route": "is_log_route",
            "class": "is_log_class",
        }

        def _should_skip_log(context: Any) -> bool:
            if context is None or not _level_name:
                return False
            attr = _LAYER_ATTR.get(_level_name)
            return bool(attr and getattr(context, attr, None) is False)

        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def outer(*args: Any, **kwargs: Any) -> Any:
                if _should_skip_log(kwargs.get("context")):
                    return await func_to_decorate(*args, **kwargs)
                return await inner(*args, **kwargs)

            return outer

        @wraps(func)
        def outer(*args: Any, **kwargs: Any) -> Any:
            if _should_skip_log(kwargs.get("context")):
                return func_to_decorate(*args, **kwargs)
            return inner(*args, **kwargs)

        return outer

    return wrapper


class ColoredLogger(CrewLogger):
    """
    Logger that automatically colorizes messages by log level.

    This class wraps crew_logger's CrewLogger and adds automatic coloring and
    level filtering. It's the standard logger for all domolibrary code.

    Default colors:
        - DEBUG: cyan
        - INFO: green
        - WARNING: yellow
        - ERROR: red
        - CRITICAL: bold_red

    Usage:
        >>> from domolibrary.utils.logging.colored_logger import get_colored_logger
        >>>
        >>> # Basic usage
        >>> logger = get_colored_logger()
        >>> await logger.info("This will be green")
        >>> await logger.warning("This will be yellow")
        >>> await logger.error("This will be red")
        >>>
        >>> # Control verbosity
        >>> logger.set_level("DEBUG")  # Show all messages
        >>> logger.set_level("WARNING")  # Show only warnings and errors
        >>>
        >>> # Check current level
        >>> print(f"Current level: {logger.get_level()}")

    Note:
        - All log methods are ASYNC - must use `await`
        - Level filtering happens at this layer before passing to crew_logger
        - Use `set_domolibrary_logger()` for global configuration
        - Use `get_colored_logger()` for module-level instances
    """

    # Log level hierarchy
    _LEVEL_HIERARCHY = {  # noqa: RUF012
        "DEBUG": 10,
        "INFO": 20,
        "WARNING": 30,
        "ERROR": 40,
        "CRITICAL": 50,
    }

    def __init__(
        self,
        base_logger: CrewLogger,
        debug_color: str = "cyan",
        info_color: str = "green",
        warning_color: str = "yellow",
        error_color: str = "bold_red",
        critical_color: str = "bold_red",
        min_level: str = "INFO",
        exclude_patterns: list[str] | None = None,
    ):
        """
        Initialize colored logger wrapper.

        Args:
            base_logger: The underlying crew_logger CrewLogger instance
            debug_color: Color for debug messages (default: cyan)
            info_color: Color for info messages (default: green)
            warning_color: Color for warning messages (default: yellow)
            error_color: Color for error messages (default: bold_red)
            critical_color: Color for critical messages (default: bold_red)
            min_level: Minimum log level to display (default: INFO)
            exclude_patterns: List of message patterns to filter out (default: None)
        """
        # Don't call super().__init__() - we're wrapping, not inheriting data
        self._logger = base_logger
        self.debug_color = debug_color
        self.info_color = info_color
        self.warning_color = warning_color
        self.error_color = error_color
        self.critical_color = critical_color
        self._min_level = self._LEVEL_HIERARCHY[min_level.upper()]
        self.exclude_patterns = exclude_patterns or []

        # Register this instance for level synchronization
        _register_colored_logger(self)

    def _should_log(self, level: str, message: str = "") -> bool:
        """Check if a message at the given level should be logged."""
        # Check level threshold
        if self._LEVEL_HIERARCHY.get(level.upper(), 0) < self._min_level:
            return False

        # Check exclude patterns
        if message and self.exclude_patterns:
            message_lower = message.lower()
            for pattern in self.exclude_patterns:
                if pattern.lower() in message_lower:
                    return False

        return True

    async def debug(
        self,
        message: str,
        method: str = "COMMENT",
        level_name: str | None = None,
        color: str | None = None,
        **context: Any,
    ) -> bool:
        """Log DEBUG level message with automatic coloring."""
        should_log = self._should_log("DEBUG", message)

        if not should_log:
            return False
        colored_msg = colorize(message, color or self.debug_color)
        return await self._logger.debug(
            colored_msg, method=method, level_name=level_name, **context
        )

    async def info(
        self,
        message: str,
        method: str = "COMMENT",
        level_name: str | None = None,
        color: str | None = None,
        **context: Any,
    ) -> bool:
        """Log INFO level message with automatic coloring."""
        if not self._should_log("INFO", message):
            return False
        colored_msg = colorize(message, color or self.info_color)
        return await self._logger.info(
            colored_msg, method=method, level_name=level_name, **context
        )

    async def warning(
        self,
        message: str,
        method: str = "COMMENT",
        level_name: str | None = None,
        color: str | None = None,
        **context: Any,
    ) -> bool:
        """Log WARNING level message with automatic coloring."""
        if not self._should_log("WARNING", message):
            return False
        colored_msg = colorize(message, color or self.warning_color)
        return await self._logger.warning(
            colored_msg, method=method, level_name=level_name, **context
        )

    async def error(
        self,
        message: str,
        method: str = "COMMENT",
        level_name: str | None = None,
        color: str | None = None,
        **context: Any,
    ) -> bool:
        """Log ERROR level message with automatic coloring."""
        if not self._should_log("ERROR", message):
            return False
        colored_msg = colorize(message, color or self.error_color)
        return await self._logger.error(
            colored_msg, method=method, level_name=level_name, **context
        )

    async def critical(
        self,
        message: str,
        method: str = "COMMENT",
        level_name: str | None = None,
        color: str | None = None,
        **context: Any,
    ) -> bool:
        """Log CRITICAL level message with automatic coloring."""
        if not self._should_log("CRITICAL", message):
            return False
        colored_msg = colorize(message, color or self.critical_color)
        return await self._logger.critical(
            colored_msg, method=method, level_name=level_name, **context
        )

    async def log(self, level: Any, message: str, **context: Any) -> bool:
        """Log with automatic coloring for crew_logger log() usage."""

        if isinstance(level, LogLevel):
            level_name = level.name
            level_enum = level
        else:
            level_name = str(level).upper()
            try:
                level_enum = LogLevel[level_name]
            except (KeyError, AttributeError):
                level_enum = LogLevel.INFO
                level_name = "INFO"

        if not self._should_log(level_name, message):
            return False

        color = {
            "DEBUG": self.debug_color,
            "INFO": self.info_color,
            "WARNING": self.warning_color,
            "ERROR": self.error_color,
            "CRITICAL": self.critical_color,
        }.get(level_name)

        colored_msg = colorize(message, color)
        return await self._logger.log(level=level_enum, message=colored_msg, **context)

    # Sync variants. Use these from non-async code; async code uses `await logger.x(...)`.
    # They delegate to the `crew_logger` logger's `*_sync` methods and apply
    # the same level filtering and coloring as the coroutine methods. They return None.
    def _log_sync(
        self, level_name: str, message: str, color: str, **context: Any
    ) -> None:
        if not self._should_log(level_name, message):
            return
        getattr(self._logger, f"{level_name.lower()}_sync")(
            colorize(message, color), **context
        )

    def debug_sync(
        self, message: str, color: str | None = None, **context: Any
    ) -> None:
        """Sync DEBUG log."""
        self._log_sync("DEBUG", message, color or self.debug_color, **context)

    def info_sync(self, message: str, color: str | None = None, **context: Any) -> None:
        """Sync INFO log."""
        self._log_sync("INFO", message, color or self.info_color, **context)

    def warning_sync(
        self, message: str, color: str | None = None, **context: Any
    ) -> None:
        """Sync WARNING log."""
        self._log_sync("WARNING", message, color or self.warning_color, **context)

    def error_sync(
        self, message: str, color: str | None = None, **context: Any
    ) -> None:
        """Sync ERROR log."""
        self._log_sync("ERROR", message, color or self.error_color, **context)

    def exception_sync(
        self, message: str, color: str | None = None, **context: Any
    ) -> None:
        """Sync ERROR log that records the active exception (call from an except block)."""
        if not self._should_log("ERROR", message):
            return
        self._logger.exception_sync(
            colorize(message, color or self.error_color), **context
        )

    def critical_sync(
        self, message: str, color: str | None = None, **context: Any
    ) -> None:
        """Sync CRITICAL log."""
        self._log_sync("CRITICAL", message, color or self.critical_color, **context)

    def log_sync(self, level: Any, message: str, **context: Any) -> None:
        """Sync counterpart of `log`.

        Keywords go to crew_logger unchanged, including ``color`` and
        ``level_name``, which its ``log_call`` passes for sync functions.
        """
        name = getattr(level, "name", str(level)).upper()
        if name not in self._LEVEL_HIERARCHY:
            name = "INFO"
        if not self._should_log(name, message):
            return
        color = {
            "DEBUG": self.debug_color,
            "INFO": self.info_color,
            "WARNING": self.warning_color,
            "ERROR": self.error_color,
            "CRITICAL": self.critical_color,
        }[name]
        self._logger.log_sync(LogLevel[name], colorize(message, color), **context)

    # Delegate all other methods to the underlying logger
    def __getattr__(self, name):
        """Delegate unknown attributes to the underlying logger."""
        return getattr(self._logger, name)

    def set_level(self, level: str):
        """
        Set the minimum log level for this logger.

        Args:
            level: Log level name - 'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'

        Example:
            >>> logger = get_colored_logger()
            >>> logger.set_level('WARNING')  # Only show WARNING and above
            >>> logger.set_level('ERROR')    # Only show ERROR and CRITICAL
            >>> logger.set_level('INFO')     # Show INFO and above (default)
        """
        level_upper = level.upper()
        if level_upper not in self._LEVEL_HIERARCHY:
            valid_levels = ", ".join(self._LEVEL_HIERARCHY.keys())
            raise ValueError(
                f"Invalid log level '{level}'. Valid levels: {valid_levels}"
            )

        self._min_level = self._LEVEL_HIERARCHY[level_upper]
        return self

    def get_level(self) -> str:
        """
        Get the current minimum log level.

        Returns:
            Current log level name (e.g., 'INFO', 'WARNING', 'ERROR')

        Example:
            >>> logger = get_colored_logger()
            >>> logger.get_level()
            'INFO'
        """
        for name, value in self._LEVEL_HIERARCHY.items():
            if value == self._min_level:
                return name
        return "INFO"  # Default


def get_colored_logger(  # noqa: C901
    app_name: str | None = None,
    debug_color: str = "cyan",
    info_color: str = "green",
    warning_color: str = "yellow",
    error_color: str = "bold_red",
    critical_color: str = "bold_red",
    env: str = "development",
    exclude_patterns: list[str] | None = None,
    min_level: str | None = None,
    enable_datadog: bool | None = None,
    set_as_global: bool = False,
) -> ColoredLogger:
    """
    Get or create a colored logger instance with advanced features.

    **Standard Usage (Module-Level):**
    Call with no parameters to get the existing global logger. This is the recommended
    pattern for module-level logger variables:
        >>> logger = get_colored_logger()  # Gets existing global logger

    **Advanced Usage (Script Entry Points):**
    Pass app_name to create a new logger with custom handlers. Use set_as_global=True
    to make it the global logger. For most cases, prefer set_domolibrary_logger() instead.

    Args:
        app_name: Name of the application for logging context (default: None)
            If provided, creates a NEW logger with handlers. If None, returns existing global logger.
        debug_color: Color for debug messages (default: cyan)
        info_color: Color for info messages (default: green)
        warning_color: Color for warning messages (default: yellow)
        error_color: Color for error messages (default: bold_red)
        critical_color: Color for critical messages (default: bold_red)
        env: Environment name ('development', 'production', 'staging', etc.)
        exclude_patterns: List of message patterns to filter out (default: None)
        min_level: Minimum log level to display (default: inherit from global logger or INFO)
        enable_datadog: Enable Datadog handler (auto-detect from env if None)
        set_as_global: Set this as crew_logger's global logger (default: False)
            Only set to True when configuring at entry points. Modules should leave as False.

    Returns:
        ColoredLogger instance with automatic color application

    Example:
        >>> # Standard usage - get existing global logger (recommended for modules)
        >>> logger = get_colored_logger()
        >>> await logger.info("Success!")  # Will be green
        >>>
        >>> # Advanced usage - create new logger at entry point
        >>> logger = get_colored_logger(
        ...     app_name="MyApp",
        ...     min_level="DEBUG",
        ...     set_as_global=True,  # Set as global for all modules
        ... )
        >>>
        >>> # For entry points, prefer set_domolibrary_logger() instead:
        >>> from domolibrary.utils.logging.colored_logger import set_domolibrary_logger
        >>> logger = set_domolibrary_logger(app_name="MyApp", min_level="DEBUG")
    """
    # Always get the current global logger
    current_global = _get_global_logger(app_name=app_name or "domolibrary")

    # If the global logger is already a ColoredLogger, return it directly
    # This ensures all modules share the same logger instance
    if (
        isinstance(current_global, ColoredLogger)
        and not app_name
        and not enable_datadog
    ):
        return current_global

    # If min_level not specified, inherit from existing ColoredLogger or use INFO as default
    if min_level is None:
        if isinstance(current_global, ColoredLogger):
            # Inherit level from existing global ColoredLogger
            min_level = current_global.get_level()
        else:
            min_level = "INFO"

    # Auto-detect Datadog enablement from environment
    if enable_datadog is None:
        enable_datadog = env.lower() in ("production", "prod", "staging")

    # If advanced features are requested, create a new logger with config
    if app_name or enable_datadog:
        # Convert min_level string to LogLevel enum
        log_level_enum = LogLevel.INFO
        try:  # noqa: SIM105
            log_level_enum = LogLevel[min_level.upper()]
        except (KeyError, AttributeError):
            pass  # Keep INFO default

        console_cfg = _console_config(log_level_enum)
        handlers_cfg = [HandlerConfig(type=console_cfg.output_mode, config=console_cfg)]

        # Datadog handler (if enabled)
        if enable_datadog:
            datadog_api_key = os.getenv("DATADOG_API_KEY")
            if not datadog_api_key:
                # stderr, not the logger: this runs while the logger is still being
                # built, so logging through it here would be circular.
                sys.stderr.write(
                    "[WARNING] Datadog requested but DATADOG_API_KEY not set. Datadog logging disabled."
                    + "\n"
                )
            else:
                try:
                    dd_cfg = DatadogLogConfig(
                        api_key=datadog_api_key,
                        site=os.getenv("DATADOG_SITE", "datadoghq.com"),
                        service=app_name or "domolibrary",
                        env=env,
                        level=log_level_enum,
                    )
                    handlers_cfg.append(
                        HandlerConfig(
                            type="cloud",
                            config=dd_cfg,
                            platform_config=dd_cfg.to_platform_config(),
                        )
                    )
                except (ImportError, AttributeError):
                    # stderr, not the logger: bootstrap code, see above.
                    sys.stderr.write(
                        "[WARNING] Datadog handler not available. Install crew-logger[datadog]."
                        + "\n"
                    )

        if len(handlers_cfg) == 1:
            base_config = console_cfg
        else:
            base_config = MultiHandlerLogConfig(
                handlers=handlers_cfg,
                level=log_level_enum,
            )

        # Create new logger with config
        # Note: Filtering is done by ColoredLogger wrapper, not the base CrewLogger
        base_logger = CrewLogger(
            config=base_config,
            app_name=app_name or "domolibrary",
        )

        # Create colored wrapper
        new_logger = ColoredLogger(
            base_logger=base_logger,
            debug_color=debug_color,
            info_color=info_color,
            warning_color=warning_color,
            error_color=error_color,
            critical_color=critical_color,
            min_level=min_level,
            exclude_patterns=exclude_patterns,
        )

        # Set as global logger
        if set_as_global:
            set_global_logger(new_logger)

        return new_logger

    # Simple path: wrap existing global logger (no caching)
    # Create a temporary wrapper - caller should store if needed
    colored = ColoredLogger(
        base_logger=current_global,
        debug_color=debug_color,
        info_color=info_color,
        warning_color=warning_color,
        error_color=error_color,
        critical_color=critical_color,
        min_level=min_level,
        exclude_patterns=exclude_patterns,
    )

    # Enable DEBUG output on underlying crew_logger if min_level is DEBUG
    if min_level.upper() == "DEBUG":
        current_global.show_debugging = True
        colored.show_debugging = True
        # Also lower the handler levels: crew_logger filters each record against
        # ``handler.config.level``, so without this DEBUG never reaches a sink.
        if hasattr(current_global, "handlers"):
            for handler in current_global.handlers:
                if hasattr(handler, "log_level"):
                    handler.log_level = LogLevel.DEBUG
                handler_config = getattr(handler, "config", None)
                if handler_config is not None and hasattr(handler_config, "level"):
                    handler_config.level = LogLevel.DEBUG

    return colored


def set_domolibrary_logger(
    logger: ColoredLogger | None = None,
    set_as_global: bool = True,
    **kwargs,
) -> ColoredLogger:
    """
    Explicitly set the domolibrary logger, optionally making it the global logger.

    This is the recommended way to configure logging for domolibrary if you want
    colored output throughout the library.

    Args:
        logger: Existing ColoredLogger instance, or None to create a new one
        set_as_global: Set this as crew_logger's global logger (default: True)
        **kwargs: Arguments to pass to get_colored_logger if creating a new instance

    Returns:
        The ColoredLogger instance

    Example:
        >>> # Option 1: Use default colored logger
        >>> from domolibrary.utils.logging.colored_logger import set_domolibrary_logger
        >>> logger = set_domolibrary_logger()
        >>>
        >>> # Option 2: Create with custom colors
        >>> logger = set_domolibrary_logger(
        ...     info_color="blue",
        ...     error_color="magenta"
        ... )
        >>>
        >>> # Option 3: Use your own ColoredLogger
        >>> my_logger = ColoredLogger(base_logger=my_base_logger)
        >>> set_domolibrary_logger(logger=my_logger)
    """
    if logger is None:
        logger = get_colored_logger(set_as_global=True, **kwargs)

    if set_as_global:
        set_global_logger(logger)
        # Update all existing loggers to use the same level
        # This ensures module-level loggers created before this call
        # get their levels synchronized
        _update_all_loggers_level(logger.get_level())

    return logger


async def flush_logs() -> None:
    """Send every queued log record now.

    crew_logger writes console and file lines before an awaited or ``*_sync``
    log call returns. Handlers that do network I/O (Datadog and other cloud
    sinks) queue records and send them at 100 entries, every 30 s, on
    ``flush()``/``close()`` and at interpreter exit. This call sends them
    without waiting. ``async with`` on a ``DomoAuth`` calls it on exit; a script
    that does not use ``async with`` can call it at the end::

        set_domolibrary_logger(min_level="DEBUG")
        ...
        await flush_logs()

    Flushes the global logger and the logger under each live module-level
    ``ColoredLogger`` (they can differ when the global was replaced after import).
    """
    seen: set[int] = set()
    targets: list[Any] = [_get_global_logger()]
    for ref in _colored_logger_registry:
        wrapper = ref()
        if wrapper is not None:
            targets.append(wrapper._logger)
    for target in targets:
        if id(target) in seen:
            continue
        seen.add(id(target))
        await target.flush()
