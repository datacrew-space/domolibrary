"""conftest for DomoDataflow layout_optimizer tests.

Mocks the ``cl`` package (crew-logger) before any domolibrary imports
so that the test suite can run without the private dependency.
"""

import enum
import importlib.util
import sys
import types
from unittest.mock import MagicMock


def _install_cl_mock() -> None:
    """Install a minimal mock for the ``cl`` package tree.

    The real ``cl`` (crew-logger) is a private dependency that is not
    available on PyPI.  We mock it just enough for the domolibrary import
    chain to succeed.
    """
    # If already installed (e.g. in a full dev environment), skip
    if "cl" in sys.modules and hasattr(sys.modules["cl"], "__path__"):
        return
    # Installed but not yet imported: a mock here would shadow the real package
    # and leave the domolibrary logger as None when this folder runs alone.
    if importlib.util.find_spec("cl") is not None:
        return

    # --- LogLevel enum (must be subscriptable for LogLevel[...]) ---
    LogLevel = enum.IntEnum(
        "LogLevel",
        [("DEBUG", 10), ("INFO", 20), ("WARNING", 30), ("ERROR", 40), ("CRITICAL", 50)],
    )

    # --- Helper to create mock modules ---
    def _mod(name: str, **attrs) -> types.ModuleType:
        m = types.ModuleType(name)
        m.__package__ = name
        m.__path__ = [f"mock_{name}"]
        for k, v in attrs.items():
            setattr(m, k, v)
        sys.modules[name] = m
        return m

    # Top-level cl package
    _mod(
        "cl",
        CrewLogger=type("CrewLogger", (), {}),
        get_logger=MagicMock(return_value=None),
        set_global_logger=MagicMock(return_value=None),
    )

    # cl.configs
    _mod("cl.configs")
    _mod("cl.configs.multi_handler", HandlerConfig=type("HandlerConfig", (), {}))

    # cl.decorators
    def _identity_decorator(*a, **kw):
        def wrapper(f):
            return f

        return wrapper

    _mod("cl.decorators", log_function_call=_identity_decorator)

    # cl.client
    _mod("cl.client")
    _mod("cl.client.enums", LogLevel=LogLevel)

    # cl.client.extractors
    _mod(
        "cl.client.extractors",
        EntityExtractor=type("EntityExtractor", (), {}),
        ResultProcessor=type("ResultProcessor", (), {}),
    )

    # cl.client.models
    _mod(
        "cl.client.models",
        LogEntry=type("LogEntry", (), {}),
        LogContext=type("LogContext", (), {}),
        LogResult=type("LogResult", (), {}),
        LogEntity=type("LogEntity", (), {}),
        HTTPDetails=type("HTTPDetails", (), {}),
    )


# Install the mock before anything else imports domolibrary
_install_cl_mock()
