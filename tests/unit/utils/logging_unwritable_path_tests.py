"""Importing the library must survive a log file that cannot be created."""

import os
import subprocess
import sys


def test_import_and_log_with_unwritable_log_path(tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where a folder should be")
    env = {
        **os.environ,
        "CREW_LOGGER_DEFAULT_LOG_PATH": str(blocker / "sub" / "crew_logger.log"),
    }
    env.pop("DOMOLIBRARY_LOG_STREAM", None)
    code = (
        "import asyncio\n"
        "from domolibrary.utils.logging.colored_logger import get_colored_logger\n"
        "asyncio.run(get_colored_logger().info('probe'))\n"
    )

    result = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "failed to initialize 'file' log handler" in result.stderr
