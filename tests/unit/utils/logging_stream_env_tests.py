"""DOMOLIBRARY_LOG_STREAM routes library logs off stdout (issue #1780)."""

import subprocess
import sys

import pytest

_SCRIPT = (
    "import asyncio\n"
    "from domolibrary.utils.logging.colored_logger import get_colored_logger\n"
    "async def main():\n"
    "    log = get_colored_logger()\n"
    "    await log.error('stream-probe-line')\n"
    "    await log.flush()\n"
    "asyncio.run(main())\n"
)


def _run(env_value: str | None, tmp_path) -> subprocess.CompletedProcess:
    import os

    env = {
        **os.environ,
        "CREW_LOGGER_DEFAULT_LOG_PATH": str(tmp_path / "crew_logger.log"),
    }
    env.pop("DOMOLIBRARY_LOG_STREAM", None)
    if env_value is not None:
        env["DOMOLIBRARY_LOG_STREAM"] = env_value
    return subprocess.run(
        [sys.executable, "-c", _SCRIPT],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )


@pytest.mark.unit
def test_default_logs_to_stdout(tmp_path):
    res = _run(None, tmp_path)
    assert "stream-probe-line" in res.stdout


@pytest.mark.unit
def test_stderr_keeps_stdout_clean(tmp_path):
    res = _run("stderr", tmp_path)
    assert "stream-probe-line" not in res.stdout
    assert "stream-probe-line" in res.stderr


@pytest.mark.unit
def test_file_path_receives_logs(tmp_path):
    target = tmp_path / "out.log"
    res = _run(str(target), tmp_path)
    assert "stream-probe-line" not in res.stdout
    assert "stream-probe-line" in target.read_text()


_DEBUG_SCRIPT = (
    "import asyncio\n"
    "from domolibrary.utils.logging.colored_logger import set_domolibrary_logger\n"
    "async def main():\n"
    "    log = set_domolibrary_logger({kwargs})\n"
    "    await log.debug('stream-debug-line')\n"
    "    await log.flush()\n"
    "asyncio.run(main())\n"
)


@pytest.mark.parametrize(
    "kwargs",
    ['min_level="DEBUG"', 'app_name="probe", min_level="DEBUG"'],
    ids=["global-wrap", "new-logger"],
)
@pytest.mark.unit
def test_stderr_survives_set_domolibrary_logger_at_debug(tmp_path, kwargs):
    import os

    env = {
        **os.environ,
        "CREW_LOGGER_DEFAULT_LOG_PATH": str(tmp_path / "crew_logger.log"),
        "DOMOLIBRARY_LOG_STREAM": "stderr",
    }
    res = subprocess.run(
        [sys.executable, "-c", _DEBUG_SCRIPT.format(kwargs=kwargs)],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert "stream-debug-line" not in res.stdout
    assert "stream-debug-line" in res.stderr


@pytest.mark.unit
def test_unwritable_destination_raises_named_error(tmp_path):
    target = tmp_path / "missing-dir" / "out.log"
    res = _run(str(target), tmp_path)
    assert res.returncode != 0
    assert "LogStreamConfigError" in res.stderr
    assert "DOMOLIBRARY_LOG_STREAM" in res.stderr
