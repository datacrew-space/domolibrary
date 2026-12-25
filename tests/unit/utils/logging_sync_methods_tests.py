"""ColoredLogger *_sync methods: level filtering and exclusion apply like the async ones."""

import crew_logger.logger as crew_logger_module
import pytest

from domolibrary.utils.logging.colored_logger import (
    ColoredLogger,
    get_colored_logger,
    log_call,
)
from domolibrary.utils.logging.expected_status import expected_statuses


@pytest.fixture
def log_path(tmp_path, monkeypatch):
    # A real crew-logger writing to a real file; DEFAULT_LOG_PATH is read at import
    # time, so patch the module attribute rather than the environment.
    path = tmp_path / "domolibrary-sync.log"
    monkeypatch.setattr(crew_logger_module, "DEFAULT_LOG_PATH", str(path))
    monkeypatch.setattr(crew_logger_module, "_global_logger", None)
    return path


@pytest.fixture
def file_logger(log_path):
    return ColoredLogger(
        crew_logger_module.get_logger("domolibrary_sync_tests"), min_level="DEBUG"
    )


def _text(path) -> str:
    return path.read_text() if path.exists() else ""


def test_sync_log_without_a_loop_is_written_before_returning(file_logger, log_path):
    file_logger.warning_sync("sync-reaches-the-file")

    assert "sync-reaches-the-file" in _text(log_path)


async def test_sync_log_inside_a_loop_is_written_by_flush(file_logger, log_path):
    file_logger.info_sync("scheduled-then-flushed")
    await file_logger.flush()

    assert "scheduled-then-flushed" in _text(log_path)


async def test_exception_sync_inside_a_loop_records_the_exception(
    file_logger, log_path
):
    try:
        raise ValueError("boom-from-domolibrary")
    except ValueError:
        file_logger.exception_sync("handled failure")
    await file_logger.flush()

    assert "boom-from-domolibrary" in _text(log_path)


def test_sync_method_below_min_level_is_dropped_before_reaching_crew_logger():
    # Below the threshold nothing is forwarded, so this passes even on a
    # crew-logger without the sync API: it proves the wrapper filters first.
    quiet = ColoredLogger(get_colored_logger()._logger, min_level="ERROR")

    assert quiet.info_sync("dropped") is None
    assert quiet.debug_sync("dropped") is None
    assert quiet.warning_sync("dropped") is None


def test_sync_method_honours_exclude_patterns():
    logger = ColoredLogger(
        get_colored_logger()._logger, min_level="DEBUG", exclude_patterns=["secret"]
    )

    assert logger.error_sync("contains a SECRET token") is None


@pytest.mark.parametrize(
    "name", ["debug", "info", "warning", "error", "exception", "critical", "log"]
)
def test_every_async_level_has_an_explicit_sync_twin(name):
    # Defined on the class itself, not resolved through __getattr__.
    assert f"{name}_sync" in vars(ColoredLogger)


def test_log_call_on_a_sync_function_accepts_a_colored_logger(file_logger, log_path):
    # crew_logger calls ``log_sync`` with ``color`` and ``level_name`` keywords.
    @log_call(logger=file_logger, level_name="probe")
    def decorated_sync_probe():
        return 1

    assert decorated_sync_probe() == 1
    assert "decorated_sync_probe" in _text(log_path)


class _StatusError(Exception):
    def __init__(self, status):
        super().__init__(f"status {status}")
        self.status = status


@pytest.mark.parametrize(("status", "logged"), [(404, False), (500, True)])
async def test_sync_log_call_demotes_expected_statuses(log_path, status, logged):
    @log_call()
    def failing_sync_probe():
        raise _StatusError(status)

    @expected_statuses(404)
    async def route():
        failing_sync_probe()

    with pytest.raises(_StatusError):
        await route()

    # The default handlers are at INFO, so a record demoted to DEBUG is not written.
    assert ("failing_sync_probe" in _text(log_path)) is logged
