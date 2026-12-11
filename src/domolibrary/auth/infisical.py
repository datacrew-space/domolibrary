"""Opt-in secrets provider backed by the Infisical CLI.

Nothing calls this module unless ``DOMOLIBRARY_SECRETS_PROVIDER`` is set to
``domolibrary.auth.infisical:infisical_provider`` (``/setup`` writes it), or a caller passes
``infisical_provider`` as ``provider=``. It shells out to the ``infisical`` CLI, so the
PyPI package gains no dependency. The CLI picks the project from the ``.infisical.json``
that ``infisical init`` wrote at the repo root, and the login from ``infisical login``.

Settings, read from the environment or the repo-root ``.env``:

- ``DOMOLIBRARY_INFISICAL_PATH``: the secret folder, default ``/``.
- ``DOMOLIBRARY_INFISICAL_ENV``: the Infisical environment, default the CLI's own (``dev``).

A secret value is only ever the CLI's stdout. It is never logged and never put in an
exception message.
"""

import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from ..base.exceptions import AuthError
from .secrets_provider import _repo_root, env_provider

__all__ = [
    "INFISICAL_ENV_SETTING",
    "INFISICAL_PATH_SETTING",
    "CliRunner",
    "InfisicalCliError",
    "InfisicalCliNotFoundError",
    "InfisicalNotLoggedInError",
    "infisical_provider",
]

INFISICAL_PATH_SETTING = "DOMOLIBRARY_INFISICAL_PATH"
INFISICAL_ENV_SETTING = "DOMOLIBRARY_INFISICAL_ENV"

_CLI_TIMEOUT_SECONDS = 30
_NOT_LOGGED_IN_HINTS = (
    "not logged in",
    "infisical login",
    "infisical init",
    "unauthorized",
    "unauthenticated",
    "logged in details",
    "expired",
    "projectid",
    "project id",
)
_FIX = "Run `infisical login` (and `infisical init` in the repo root)."

CliRunner = Callable[[Sequence[str], Path], "subprocess.CompletedProcess[str]"]
"""Runs the CLI with ``argv`` from the working directory, returns the finished process."""


class InfisicalCliNotFoundError(AuthError):
    """The ``infisical`` CLI is not installed or not on ``PATH``."""

    def __init__(self):
        super().__init__(
            message=f"the `infisical` CLI was not found on PATH. Install it, then {_FIX}"
        )


class InfisicalNotLoggedInError(AuthError):
    """The Infisical CLI has no login or no project for this repo."""

    def __init__(self):
        super().__init__(
            message=f"the Infisical CLI is not logged in or has no project here. {_FIX}"
        )


class InfisicalCliError(AuthError):
    """The Infisical CLI failed for a reason other than login or a missing CLI.

    Carries the exit code (``None`` when the CLI never finished) and a fixed hint. The
    CLI's own output is dropped on purpose: it can carry a secret value.
    """

    def __init__(self, returncode: int | None, reason: str = "failed"):
        self.returncode = returncode
        exit_code = "" if returncode is None else f" (exit {returncode})"
        super().__init__(
            message=(
                f"the Infisical CLI {reason}{exit_code}. Check "
                f"{INFISICAL_PATH_SETTING}, {INFISICAL_ENV_SETTING} and the CLI's "
                "login."
            )
        )


def _run_cli(argv: Sequence[str], cwd: Path) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        list(argv),
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=_CLI_TIMEOUT_SECONDS,
        check=False,
    )


def infisical_provider(name: str, *, runner: CliRunner | None = None) -> str | None:
    """Read the secret ``name`` through the Infisical CLI.

    Returns ``None`` when Infisical has no such secret or its value is empty, so
    ``get_secret`` raises ``SecretNotFoundError``. ``runner`` replaces the subprocess
    call (tests); bind it with ``functools.partial`` to use this as a provider.

    Raises:
        InfisicalCliNotFoundError: the ``infisical`` CLI is not installed.
        InfisicalNotLoggedInError: the CLI is not logged in, or no project is set.
        InfisicalCliError: the CLI failed for any other reason.
    """
    run = runner or _run_cli
    argv = ["infisical", "secrets", "get", "--plain", "--silent"]
    argv += ["--path", env_provider(INFISICAL_PATH_SETTING) or "/"]
    if infisical_env := env_provider(INFISICAL_ENV_SETTING):
        argv += ["--env", infisical_env]
    argv += ["--", name]

    cli_not_found: FileNotFoundError | None = None
    unfinished_reason = None
    try:
        result = run(argv, _repo_root(Path.cwd()))
    except FileNotFoundError as error:
        cli_not_found = error  # carries no CLI output, so safe to chain
    except subprocess.TimeoutExpired:
        unfinished_reason = "timed out"
    except PermissionError:
        unfinished_reason = "could not be executed"
    # Raised outside the handlers so no exception (whose output or stdout attributes
    # can hold a secret value) is chained as __cause__ or __context__.
    if cli_not_found:
        raise InfisicalCliNotFoundError() from cli_not_found
    if unfinished_reason:
        raise InfisicalCliError(None, unfinished_reason)

    if result.returncode != 0:
        lowered = (result.stderr or "").lower()
        if any(hint in lowered for hint in _NOT_LOGGED_IN_HINTS):
            raise InfisicalNotLoggedInError()
        raise InfisicalCliError(result.returncode)

    # With --plain a secret Infisical lacks prints nothing and exits 0. (The CLI marks
    # --plain deprecated for --output, but 0.43.137 offers only yaml/json/dotenv there.)
    value = result.stdout.removesuffix("\n").removesuffix("\r")
    return value if value.strip() else None
